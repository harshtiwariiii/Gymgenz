from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app import models
from app.core.saas import effective_tier
from app.core.security import hash_password
from app.core.timeutils import gym_today
from app.models import new_id
from app.repositories.domain import MemberRepository, UserRepository
from app.services import audit
from app.services.locks import lock_gym

ERASED_NAME = "Erased member"
PROFILE_FIELDS = ("name", "mobile_number", "email", "address", "emergency_contact", "join_date", "status", "whatsapp_consent", "daily_kcal_target",
                  "body_weight_kg", "weight_goal", "target_weight_kg")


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
        lock_gym(self.db, gym.id)  # two desks adding members at once can't pass the limit together
        tier = effective_tier(gym, gym_today(gym.timezone))
        if tier.member_limit is not None and self.repo.count(gym.id) >= tier.member_limit:
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail=f"The {tier.name} plan allows {tier.member_limit} members. Upgrade to add more.",
            )
        member_id = new_id()
        audit.record(self.db, gym.id, actor, "member.create", "member", member_id, data.get("name"))
        member = self.repo.create({**data, "id": member_id, "gym_id": gym.id})
        self._log_weight(gym, member, data)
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
        audit.record(self.db, gym_id, actor, "member.update", "member", member.id, ", ".join(sorted(data)))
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
        if member.user:
            member.user.is_active = False
            member.user.token_version += 1

    def create_login(self, gym_id: str, member_id: str, email: str, password: str, actor: models.User) -> models.Member:
        member = self._get(gym_id, member_id)
        if member.status == "archived":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Archived members can't get a login")
        if member.user_id:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This member already has a login. Reset the password instead.")
        if UserRepository(self.db).by_email(email):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
        role = self.db.scalar(select(models.Role).where(models.Role.name == "member"))
        user = models.User(id=new_id(), gym_id=gym_id, role=role, name=member.name, email=email.lower(), password_hash=hash_password(password))
        self.db.add(user)
        member.user_id = user.id
        audit.record(self.db, gym_id, actor, "member.login.create", "member", member.id, email.lower())
        self.db.commit()
        self.db.refresh(member)
        return member

    def update_login(self, gym_id: str, member_id: str, password: str | None, is_active: bool | None, actor: models.User) -> models.Member:
        member = self._get(gym_id, member_id)
        if not member.user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="This member has no login yet")
        user = member.user
        changes = []
        if password:
            user.password_hash = hash_password(password)
            user.token_version += 1  # sign out everywhere with the old password
            changes.append("password reset")
        if is_active is not None:
            if is_active and member.status == "archived":
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Unarchive the member first")
            user.is_active = is_active
            if not is_active:
                user.token_version += 1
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
            "memberships": rows(M.Membership, M.Membership.start_date, ("start_date", "expiry_date", "status", "frozen_from", "frozen_until", "cancelled_on"),
                                lambda m: {"plan": m.plan.name}),
            "invoices": rows(M.Invoice, M.Invoice.issued_on, ("invoice_number", "issued_on", "amount", "due_amount", "status")),
            "payments": rows(M.Payment, M.Payment.payment_date, ("payment_date", "amount", "paid_amount", "due_amount", "payment_method", "reference", "status")),
            "attendance": rows(M.AttendanceRecord, M.AttendanceRecord.check_in_time, ("check_in_time", "check_out_time", "duration_minutes")),
            "food_logs": rows(M.FoodLog, M.FoodLog.log_date, ("log_date", "meal", "grams", "extra_oil_tsp", "kcal", "protein_g", "carbs_g", "fat_g"),
                              lambda f: {"food": f.food.name}),
            "workout_sets": rows(M.WorkoutSet, M.WorkoutSet.performed_on, ("performed_on", "weight_kg", "load_kg", "reps", "e1rm_kg"), lambda w: {"exercise": w.exercise.name}),
            "body_logs": rows(M.BodyLog, M.BodyLog.logged_on, ("logged_on", "weight_kg", "waist_cm", "chest_cm", "arm_cm", "thigh_cm")),
            "notifications": rows(M.Notification, M.Notification.created_at, ("created_at", "channel", "title", "message", "status")),
        }

    def request_erasure(self, gym_id: str, member: models.Member) -> None:
        """The member asks from the app; the owner sees it and carries it out."""
        if member.erasure_requested_at is None:
            member.erasure_requested_at = datetime.now(UTC)
            self.db.add(models.Notification(
                gym_id=gym_id, member_id=None, channel="in_app", notification_type="erasure_request",
                title="Data deletion request", status="pending",
                message=f"{member.name} asked for their data to be deleted. Open Members, find them and choose Erase data.",
            ))
            audit.record(self.db, gym_id, member.user, "member.erasure_request", "member", member.id, None)
            self.db.commit()

    def erase(self, gym_id: str, member_id: str, actor: models.User) -> models.Member:
        """Right to erasure. Personal details, food and workout logs, reminders and the
        login are removed. Invoices and payments keep only amounts and dates, because
        tax law requires the gym to keep its accounts (books for 8 years under GST)."""
        member = self._get(gym_id, member_id)
        if member.erased_at:
            return member
        now = datetime.now(UTC)
        for model in (models.FoodLog, models.WorkoutSet, models.BodyLog, models.Notification):
            self.db.execute(delete(model).where(model.gym_id == gym_id, model.member_id == member.id))
        self.db.execute(update(models.Payment).where(models.Payment.member_id == member.id).values(note=None))
        if member.user:
            user = member.user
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
        # Older activity-log lines mention the member by name; replace it there too.
        if member.name:
            self.db.execute(
                update(models.AuditLog)
                .where(models.AuditLog.gym_id == gym_id, models.AuditLog.detail.contains(member.name))
                .values(detail=func.replace(models.AuditLog.detail, member.name, ERASED_NAME))
            )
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
        member.qr_token = new_id()
        member.status = "archived"
        member.erased_at = now
        audit.record(self.db, gym_id, actor, "member.erase", "member", member.id, "Personal data erased on request")
        self.db.commit()
        self.db.refresh(member)
        return member
