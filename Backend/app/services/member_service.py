import base64
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import and_, delete, or_, select, update
from sqlalchemy.orm import Session

from app import models
from app.core.saas import effective_tier
from app.core.security import hash_password
from app.core.timeutils import gym_today
from app.models import new_id
from app.repositories.domain import MemberRepository, UserRepository
from app.services import audit, photos
from app.services.locks import lock_gym

ERASED_NAME = "Erased member"
PROFILE_FIELDS = ("name", "mobile_number", "email", "address", "emergency_contact", "join_date", "status", "whatsapp_consent", "daily_kcal_target",
                  "body_weight_kg", "weight_goal", "target_weight_kg", "height_cm", "birth_year", "sex", "experience", "training_days_per_week")
# What a person may change about themselves on the account page; name, join date and
# status stay with the gym.
SELF_FIELDS = ("mobile_number", "address", "emergency_contact", "whatsapp_consent", "height_cm", "birth_year", "sex", "experience", "training_days_per_week")
STAFF_LOGIN = "This record belongs to a staff login (they train here too). They manage their own password and sign-in on their account page."


def _erasure_notice(name: str) -> str:
    return f"{name} asked for their data to be deleted. Open Members, find them and choose Erase data."


def _plain(value):
    """JSON-safe: dates as ISO text, decimals as strings, the rest unchanged."""
    if value is None or isinstance(value, (bool, int, str)):
        return value
    return value.isoformat() if hasattr(value, "isoformat") else str(value)


class MemberService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = MemberRepository(db)

    def list(self, gym_id: str, q: str | None = None, status_filter: str | None = None, limit: int = 50, offset: int = 0) -> list[models.Member]:
        return self.repo.search(gym_id, q, status_filter, limit, offset)

    def create(self, gym: models.Gym, data: dict, actor: models.User) -> models.Member:
        member = self.add(gym, data, actor)
        self.db.commit()
        self.db.refresh(member)
        self._log_weight(gym, member, data)
        return member

    def add(self, gym: models.Gym, data: dict, actor: models.User) -> models.Member:
        """The new member, within the plan's limit; the caller commits."""
        lock_gym(self.db, gym.id)  # two desks adding members at once can't pass the limit together
        tier = effective_tier(gym, gym_today(gym.timezone))
        if tier.member_limit is not None and self.repo.count(gym.id) >= tier.member_limit:
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail=f"The {tier.name} plan allows {tier.member_limit} members. Upgrade to add more.",
            )
        member_id = new_id()
        audit.record(self.db, gym.id, actor, "member.create", "member", member_id, data.get("name"))
        member = models.Member(**data, id=member_id, gym_id=gym.id)
        self.db.add(member)
        self.db.flush()
        return member

    def _log_weight(self, gym: models.Gym, member: models.Member, data: dict) -> None:
        """A weight typed on the member form is also today's weigh-in, so the history has it."""
        if data.get("body_weight_kg") is not None:
            from app.services.body_service import BodyService
            BodyService(self.db).upsert(gym, member, None, {"weight_kg": data["body_weight_kg"]}, None)

    def _get(self, gym_id: str, member_id: str) -> models.Member:
        member = self.repo.get(member_id)
        if not member or member.gym_id != gym_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Member not found")
        return member

    def get(self, gym_id: str, member_id: str) -> models.Member:
        return self._get(gym_id, member_id)

    def update(self, gym_id: str, member_id: str, data: dict, actor: models.User) -> models.Member:
        member = self._get(gym_id, member_id)
        if member.erased_at:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This member's data was erased")
        changed = [field.replace("_", " ") for field in sorted(data) if getattr(member, field) != data[field]]
        if changed:
            audit.record(self.db, gym_id, actor, "member.update", "member", member.id, f"{member.name}: {', '.join(changed)}")
        if data.get("status") == "archived":
            self._disable_login(member)
        member = self.repo.update(member, data)
        self._log_weight(member.gym, member, data)
        return member

    def archive(self, gym_id: str, member_id: str, actor: models.User) -> None:
        """Soft delete: history (payments, attendance) keeps its foreign keys; the login stops working."""
        member = self._get(gym_id, member_id)
        audit.record(self.db, gym_id, actor, "member.archive", "member", member.id, member.name)
        self._disable_login(member)
        self.repo.update(member, {"status": "archived"})

    # Member app logins ---------------------------------------------------------
    def _disable_login(self, member: models.Member) -> None:
        if member.staff_login:
            member.user_id = None  # archiving the record must not lock a staff login out
            return
        if member.user:
            member.user.is_active = False
            self._end_sessions(member.user)

    def _end_sessions(self, user: models.User) -> None:
        """Old tokens stop working, and the devices drop off the account page's list."""
        user.token_version += 1
        self.db.execute(update(models.RefreshSession).where(models.RefreshSession.user_id == user.id, models.RefreshSession.revoked_at.is_(None))
                        .values(revoked_at=datetime.now(UTC)))

    def create_login(self, gym_id: str, member_id: str, email: str, password: str, actor: models.User) -> models.Member:
        member = self._get(gym_id, member_id)
        if member.status == "archived":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Archived members can't get a login")
        if member.user_id:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This member already has a login. Reset the password instead.")
        if UserRepository(self.db).by_email(email):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
        self.add_login(member, email, hash_password(password), actor)
        self.db.commit()
        self.db.refresh(member)
        return member

    def add_login(self, member: models.Member, email: str, password_hash: str, actor: models.User) -> None:
        """The caller has checked that the email is free, and commits."""
        role = self.db.scalar(select(models.Role).where(models.Role.name == "member"))
        user = models.User(id=new_id(), gym_id=member.gym_id, role=role, name=member.name, email=email.lower(), password_hash=password_hash)
        self.db.add(user)
        self.db.flush()
        member.user_id = user.id
        audit.record(self.db, member.gym_id, actor, "member.login.create", "member", member.id, email.lower())

    def update_login(self, gym_id: str, member_id: str, password: str | None, is_active: bool | None, actor: models.User) -> models.Member:
        member = self._get(gym_id, member_id)
        if not member.user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="This member has no login yet")
        if member.staff_login:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=STAFF_LOGIN)
        user = member.user
        changes = []
        if password:
            user.password_hash = hash_password(password)
            self._end_sessions(user)  # sign out everywhere with the old password
            changes.append("password reset")
        if is_active is not None:
            if is_active and member.status == "archived":
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Unarchive the member first")
            user.is_active = is_active
            if not is_active:
                self._end_sessions(user)
            changes.append("enabled" if is_active else "disabled")
        audit.record(self.db, gym_id, actor, "member.login.update", "member", member.id, ", ".join(changes) or None)
        self.db.commit()
        self.db.refresh(member)
        return member

    # QR card --------------------------------------------------------------------
    def rotate_qr(self, gym_id: str, member_id: str, actor: models.User) -> models.Member:
        """New check-in code: the old card, or a screenshot of it, stops working."""
        member = self._get(gym_id, member_id)
        member.qr_token = new_id()
        audit.record(self.db, gym_id, actor, "member.qr_rotate", "member", member.id, member.name)
        self.db.commit()
        self.db.refresh(member)
        return member

    # DPDP Act 2023: access and erasure --------------------------------------------
    def export(self, gym_id: str, member_id: str) -> dict:
        """Everything GymFlow holds about one member, as JSON (right to access)."""
        member = self._get(gym_id, member_id)

        def rows(model, order, fields, extra=None) -> list[dict]:
            stmt = select(model).where(model.gym_id == gym_id, model.member_id == member.id).order_by(order)
            return [{**{f: _plain(getattr(r, f)) for f in fields}, **(extra(r) if extra else {})} for r in self.db.scalars(stmt).unique()]

        M = models
        return {
            "exported_at": datetime.now(UTC).isoformat(),
            "gym": member.gym.name,
            "profile": {f: _plain(getattr(member, f)) for f in PROFILE_FIELDS},
            "login_email": member.user.email if member.user else None,
            "photo": self._photo_data(member),
            "memberships": rows(M.Membership, M.Membership.start_date, ("start_date", "expiry_date", "status", "frozen_from", "frozen_until", "cancelled_on"),
                                lambda m: {"plan": m.plan.name}),
            "invoices": rows(M.Invoice, M.Invoice.issued_on, ("invoice_number", "issued_on", "amount", "due_amount", "status")),
            "payments": rows(M.Payment, M.Payment.payment_date, ("payment_date", "amount", "paid_amount", "due_amount", "payment_method", "reference", "status")),
            "upi_payments_sent": rows(M.PaymentClaim, M.PaymentClaim.created_at, ("paid_on", "amount", "reference", "status", "reject_reason")),
            "attendance": rows(M.AttendanceRecord, M.AttendanceRecord.check_in_time, ("check_in_time", "check_out_time", "duration_minutes")),
            "food_logs": rows(M.FoodLog, M.FoodLog.log_date, ("log_date", "meal", "grams", "extra_oil_tsp", "kcal", "protein_g", "carbs_g", "fat_g"),
                              lambda f: {"food": f.food.name}),
            "workout_sets": rows(M.WorkoutSet, M.WorkoutSet.performed_on, ("performed_on", "weight_kg", "load_kg", "reps", "reps_left", "e1rm_kg"),
                                 lambda w: {"exercise": w.exercise.name}),
            "own_exercises": rows(M.Exercise, M.Exercise.name, ("name", "name_hi", "primary_muscle", "equipment"),
                                  lambda e: {"secondary_muscles": e.secondary_list}),
            "body_logs": rows(M.BodyLog, M.BodyLog.logged_on, ("logged_on", "weight_kg", "waist_cm", "chest_cm", "arm_cm", "thigh_cm")),
            "notifications": rows(M.Notification, M.Notification.created_at, ("created_at", "channel", "title", "message", "status")),
        }

    def _photo_data(self, member: models.Member) -> str | None:
        photo = photos.stored_photo(self.db, photos.holder_for_member(member))
        return f"data:image/webp;base64,{base64.b64encode(photo.image).decode()}" if photo else None

    # Photo from the front desk -------------------------------------------------------
    def photo_member(self, gym_id: str, member_id: str) -> models.Member:
        """A record the front desk may add a photo to: not erased, and not a staff login's
        own record (staff add their photo on My account)."""
        member = self._get(gym_id, member_id)
        if member.erased_at:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This member's data was erased")
        if member.staff_login:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This record belongs to a staff login. They add their own photo on My account.")
        return member

    def set_photo(self, gym_id: str, member_id: str, raw: bytes, actor: models.User) -> models.Member:
        member = self.photo_member(gym_id, member_id)
        photos.set_photo(self.db, member, raw, actor)
        self.db.refresh(member)
        return member

    def remove_photo(self, gym_id: str, member_id: str, actor: models.User) -> models.Member:
        member = self.photo_member(gym_id, member_id)
        photos.remove_photo(self.db, member, actor)
        self.db.refresh(member)
        return member

    def request_erasure(self, gym_id: str, member: models.Member) -> None:
        """The member asks from the app; the owner sees it and carries it out."""
        if member.erasure_requested_at is None:
            member.erasure_requested_at = datetime.now(UTC)
            self.db.add(models.Notification(
                gym_id=gym_id, member_id=None, channel="in_app", notification_type="erasure_request",
                title="Data deletion request", status="pending", message=_erasure_notice(member.name), dedupe_key=f"erasure:{member.id}",
            ))
            audit.record(self.db, gym_id, member.user, "member.erasure_request", "member", member.id, None)
            self.db.commit()

    def erase(self, gym_id: str, member_id: str, actor: models.User) -> models.Member:
        """Right to erasure. Personal details, food and workout logs (with the member's own
        exercises), reminders, the owner's notice of her request, the login, cancel and void
        reasons, and the text of activity-log lines about her, her memberships and her payments
        are removed. Invoices and payments keep only amounts and dates, because tax law requires
        the gym to keep its accounts (books for 8 years under GST)."""
        member = self._get(gym_id, member_id)
        if member.erased_at:
            return member
        now = datetime.now(UTC)
        for model in (models.FoodLog, models.WorkoutSet, models.BodyLog, models.Notification, models.PaymentClaim):
            self.db.execute(delete(model).where(model.gym_id == gym_id, model.member_id == member.id))
        # The owner's notice of her request names her. Older notices have no key; their text is exact.
        N = models.Notification
        self.db.execute(delete(N).where(N.gym_id == gym_id, N.notification_type == "erasure_request", or_(
            N.dedupe_key == f"erasure:{member.id}", and_(N.dedupe_key.is_(None), N.message == _erasure_notice(member.name)))))
        self._clear_own_exercise_lines(gym_id, member)
        # Her own exercises go after her sets, which were the only ones using them.
        self.db.execute(delete(models.Exercise).where(models.Exercise.gym_id == gym_id, models.Exercise.member_id == member.id))
        # Lines about her memberships and payments carry her name as it was then, and the
        # reasons typed for a cancel or a void. Found by id, so a similar name stays untouched.
        for entity_type, model in (("membership", models.Membership), ("payment", models.Payment)):
            hers = select(model.id).where(model.gym_id == gym_id, model.member_id == member.id)
            self.db.execute(
                update(models.AuditLog)
                .where(models.AuditLog.gym_id == gym_id, models.AuditLog.entity_type == entity_type, models.AuditLog.entity_id.in_(hers))
                .values(detail=None)
            )
        self.db.execute(update(models.Membership).where(models.Membership.gym_id == gym_id, models.Membership.member_id == member.id).values(cancel_reason=None))
        self.db.execute(update(models.Payment).where(models.Payment.gym_id == gym_id, models.Payment.member_id == member.id).values(note=None, void_reason=None))
        photos.remove_photo(self.db, member, actor, commit=False)
        if member.staff_login:
            member.user_id = None  # the staff login stays; only this member record is erased
        elif member.user:
            user = member.user
            photos.remove_photo(self.db, user, actor, commit=False)  # a photo kept on the login before member photos moved to the record
            member.user_id = None
            self.db.flush()
            self.db.execute(delete(models.RefreshSession).where(models.RefreshSession.user_id == user.id))
            self.db.execute(delete(models.PasswordResetToken).where(models.PasswordResetToken.user_id == user.id))
            self.db.execute(delete(models.Device).where(models.Device.user_id == user.id))
            user.is_active = False
            user.token_version += 1
            user.name = ERASED_NAME
            user.email = f"erased-{user.id}@invalid.gymflow"
            user.password_hash = "!"
        member.name = ERASED_NAME
        member.mobile_number = "erased"
        member.email = None
        member.address = None
        member.emergency_contact = None
        member.body_weight_kg = None
        member.weight_goal = None
        member.target_weight_kg = None
        member.daily_kcal_target = None
        member.whatsapp_consent = False
        member.height_cm = member.birth_year = member.sex = member.experience = member.training_days_per_week = None
        member.qr_token = new_id()
        member.status = "archived"
        member.erased_at = now
        # Her own lines carry personal data in their text (login email, weights and measurements,
        # goal); they keep who did what and when. Only the line below keeps a text.
        self.db.flush()
        self.db.execute(
            update(models.AuditLog)
            .where(models.AuditLog.gym_id == gym_id, models.AuditLog.entity_type == "member", models.AuditLog.entity_id == member.id)
            .values(detail=None)
        )
        audit.record(self.db, gym_id, actor, "member.erase", "member", member.id, "Personal data erased on request")
        self.db.commit()
        self.db.refresh(member)
        return member

    def _clear_own_exercise_lines(self, gym_id: str, member: models.Member) -> None:
        """Activity-log lines about her own exercises that still exist lose their text: older
        ones carry the exercise's name. Lines are written without it now."""
        own = select(models.Exercise.id).where(models.Exercise.gym_id == gym_id, models.Exercise.member_id == member.id)
        self.db.execute(
            update(models.AuditLog)
            .where(models.AuditLog.gym_id == gym_id, models.AuditLog.entity_type == "exercise", models.AuditLog.entity_id.in_(own))
            .values(detail=None)
        )

    # My account --------------------------------------------------------------------
    def update_self(self, gym: models.Gym, member: models.Member, data: dict, actor: models.User) -> models.Member:
        """A person edits their own contact details, WhatsApp consent and training profile."""
        if member.erased_at:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This member's data was erased")
        if data.get("birth_year") is not None:
            age = gym_today(gym.timezone).year - data["birth_year"]
            if not 10 <= age <= 100:
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Birth year should make you 10 to 100 years old.")
        for field in ("address", "emergency_contact", "mobile_number"):
            if isinstance(data.get(field), str):
                data[field] = data[field].strip() or None
        if "mobile_number" in data and not data["mobile_number"]:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Mobile number can't be empty.")
        changed = sorted(f for f in data if f in SELF_FIELDS and getattr(member, f) != data[f])
        for field in changed:
            setattr(member, field, data[field])
        if changed:
            detail = f"{member.name}: {', '.join(changed).replace('_', ' ')}"
            if "whatsapp_consent" in changed:
                detail += f" (WhatsApp reminders {'on' if member.whatsapp_consent else 'off'})"
            audit.record(self.db, gym.id, actor, "member.self_update", "member", member.id, detail[:255])
        self.db.commit()
        self.db.refresh(member)
        return member

    def train_here(self, gym: models.Gym, user: models.User, member_id: str | None, mobile_number: str | None) -> models.Member:
        """A gym owner, trainer or receptionist starts tracking their own training: link a
        member record without a login (one they may have added for themselves), or make one."""
        if user.role.name not in ("gym_owner", "trainer", "receptionist") or user.gym_id != gym.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the gym's own staff can train here as a member")
        if self.db.scalar(select(models.Member).where(models.Member.user_id == user.id)):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Your login already has a member record")
        if member_id:
            member = self._get(gym.id, member_id)
            if member.user_id:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="That member already has a login, so it can't be yours")
            if member.erased_at or member.status == "archived":
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Pick an active member record")
            member.user_id = user.id
            photos.give_to_login(self.db, member, user)
            audit.record(self.db, gym.id, user, "member.staff_link", "member", member.id, f"{user.name} trains as this member")
            self.db.commit()
            self.db.refresh(member)
            return member
        member = self.create(gym, {
            "name": user.name, "mobile_number": (mobile_number or "").strip(), "email": user.email,
            "join_date": gym_today(gym.timezone), "status": "active", "whatsapp_consent": False,
        }, user)
        member.user_id = user.id
        audit.record(self.db, gym.id, user, "member.staff_link", "member", member.id, f"{user.name} trains as this member")
        self.db.commit()
        self.db.refresh(member)
        return member

    def stop_training_here(self, gym: models.Gym, user: models.User) -> None:
        """Unlink: the member record and its history stay, without a login."""
        member = self.db.scalar(select(models.Member).where(models.Member.user_id == user.id, models.Member.gym_id == gym.id))
        if member is None or not member.staff_login:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Your login has no member record to unlink")
        member.user_id = None
        audit.record(self.db, gym.id, user, "member.staff_unlink", "member", member.id, None)
        self.db.commit()
