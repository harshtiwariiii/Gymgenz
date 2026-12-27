"""The gym's own joining form. A new person scans the poster at the desk and fills in their
details on their phone; the desk checks them, and one tap makes the member, their login,
the membership with its invoice, and records the money taken."""

import secrets
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import models
from app.core.config import get_settings
from app.core.security import hash_password
from app.core.timeutils import gym_today
from app.repositories.domain import UserRepository
from app.services import audit
from app.services.billing import record_payment
from app.services.locks import lock_row
from app.services.member_service import MemberService
from app.services.membership_service import sell
from app.services.messaging import normalize_indian_mobile

CODE_LETTERS = "abcdefghjkmnpqrstuvwxyz23456789"  # none that look alike on a poster
CODE_LENGTH = 8
MAX_WAITING = 200  # per gym, so nobody can fill the table
KEEP_DAYS = 30


class JoinService:
    def __init__(self, db: Session):
        self.db = db

    # The gym's settings -------------------------------------------------------------
    def settings(self, gym: models.Gym) -> dict:
        return {"enabled": gym.join_enabled, "code": gym.join_code, "url": self.url(gym), "pending": self.waiting(gym.id)}

    @staticmethod
    def url(gym: models.Gym) -> str | None:
        return f"{get_settings().app_base_url}/join/{gym.join_code}" if gym.join_code else None

    def waiting(self, gym_id: str) -> int:
        return int(self.db.scalar(select(func.count()).select_from(models.JoinRequest).where(models.JoinRequest.gym_id == gym_id)) or 0)

    def switch(self, gym: models.Gym, enabled: bool, actor: models.User) -> dict:
        gym.join_enabled = enabled
        if enabled and not gym.join_code:
            gym.join_code = self._new_code()
        audit.record(self.db, gym.id, actor, "join_form.switch", "gym", gym.id, "on" if enabled else "off")
        self.db.commit()
        return self.settings(gym)

    def new_code(self, gym: models.Gym, actor: models.User) -> dict:
        gym.join_code = self._new_code()
        audit.record(self.db, gym.id, actor, "join_form.new_code", "gym", gym.id, None)
        self.db.commit()
        return self.settings(gym)

    def _new_code(self) -> str:
        while True:
            code = "".join(secrets.choice(CODE_LETTERS) for _ in range(CODE_LENGTH))
            if not self.db.scalar(select(models.Gym.id).where(models.Gym.join_code == code)):
                return code

    # The public form -----------------------------------------------------------------
    def open_gym(self, code: str) -> models.Gym:
        gym = self.db.scalar(select(models.Gym).where(models.Gym.join_code == code.lower()))
        if not gym or not gym.join_enabled or gym.status != "active":
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="This joining form is not open. Ask at the gym's desk.")
        return gym

    def form(self, gym: models.Gym) -> dict:
        return {"gym_name": gym.name, "city": gym.city, "language": gym.language, "plans": self._plans(gym.id)}

    def _plans(self, gym_id: str) -> list[models.MembershipPlan]:
        plan = models.MembershipPlan
        return list(self.db.scalars(select(plan).where(plan.gym_id == gym_id, plan.is_active.is_(True)).order_by(plan.duration_months, plan.price)))

    def submit(self, gym: models.Gym, data: dict) -> None:
        """Nothing about existing members or logins is given away here; the desk sees those warnings."""
        if self.waiting(gym.id) >= MAX_WAITING:
            raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Too many forms are waiting. Please ask at the desk.")
        if data.get("plan_id") and data["plan_id"] not in {p.id for p in self._plans(gym.id)}:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Pick one of the plans shown")
        password = data.pop("password", None)
        self.db.add(models.JoinRequest(**data, gym_id=gym.id, password_hash=hash_password(password) if password else None))
        self.db.commit()

    # The desk -----------------------------------------------------------------------
    def list(self, gym_id: str) -> list[dict]:
        rows = list(self.db.scalars(select(models.JoinRequest).where(models.JoinRequest.gym_id == gym_id).order_by(models.JoinRequest.created_at.desc())))
        if not rows:
            return []
        member = models.Member
        known = {normalize_indian_mobile(mobile): (member_id, name) for member_id, name, mobile in self.db.execute(
            select(member.id, member.name, member.mobile_number).where(member.gym_id == gym_id, member.erased_at.is_(None)))}
        emails = {r.email.lower() for r in rows if r.email}
        taken = set(self.db.scalars(select(func.lower(models.User.email)).where(func.lower(models.User.email).in_(emails)))) if emails else set()
        out = []
        for r in rows:
            existing = known.get(normalize_indian_mobile(r.mobile_number), (None, None))
            fields = ("id", "name", "mobile_number", "address", "emergency_contact", "weight_goal", "plan_id", "whatsapp_consent", "email", "created_at")
            out.append({**{f: getattr(r, f) for f in fields}, "existing_member_id": existing[0], "existing_member_name": existing[1],
                        "email_taken": bool(r.email and r.email.lower() in taken)})
        return out

    def _take(self, gym_id: str, request_id: str) -> models.JoinRequest:
        """The waiting form, locked: a second desk waits here, then finds it gone."""
        request = lock_row(self.db, models.JoinRequest, request_id)
        if not request or request.gym_id != gym_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="This form was already answered")
        return request

    def approve(self, gym: models.Gym, request_id: str, choice: dict, actor: models.User) -> dict:
        """All or nothing: any refusal (member limit, plan switched off, payment reference
        already used) leaves the form waiting."""
        r = self._take(gym.id, request_id)
        service = MemberService(self.db)
        try:
            member = service.add(gym, {
                "name": (choice.get("name") or "").strip() or r.name, "mobile_number": r.mobile_number, "email": r.email, "address": r.address,
                "emergency_contact": r.emergency_contact, "join_date": gym_today(gym.timezone), "status": "active",
                "whatsapp_consent": r.whatsapp_consent, "weight_goal": r.weight_goal,
            }, actor)
            login = bool(choice["create_login"] and r.email and r.password_hash and not UserRepository(self.db).by_email(r.email))
            if login:
                service.add_login(member, r.email, r.password_hash, actor)
            self.db.delete(r)
            invoice = None
            if choice.get("plan_id"):
                plan = self.db.get(models.MembershipPlan, choice["plan_id"])
                if not plan or plan.gym_id != gym.id:
                    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Plan not found")
                _, invoice = sell(self.db, gym, member, plan, actor, start_date=choice.get("start_date"))
                if choice.get("paid_amount"):
                    record_payment(self.db, gym.id, member, invoice, {
                        "paid_amount": choice["paid_amount"], "payment_date": gym_today(gym.timezone),
                        "payment_method": choice["payment_method"], "reference": choice.get("reference"),
                    }, actor)  # commits
            self.db.commit()
        except HTTPException:
            self.db.rollback()
            raise
        except IntegrityError:  # the same email got a login a moment ago
            self.db.rollback()
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Someone just used this email for a login. Try again.") from None
        self.db.refresh(member)
        return {"member": member, "login_created": login, "invoice_id": invoice.id if invoice else None, "due_amount": invoice.due_amount if invoice else None}

    def reject(self, gym_id: str, request_id: str, actor: models.User) -> None:
        r = self._take(gym_id, request_id)
        audit.record(self.db, gym_id, actor, "join_form.reject", "join_request", r.id, None)  # no name: the details go now
        self.db.delete(r)
        self.db.commit()

    def purge_unanswered(self, gym_id: str) -> int:
        """Called by the daily job; it commits."""
        cutoff = datetime.now(UTC) - timedelta(days=KEEP_DAYS)
        return self.db.execute(delete(models.JoinRequest).where(models.JoinRequest.gym_id == gym_id, models.JoinRequest.created_at < cutoff)).rowcount or 0
