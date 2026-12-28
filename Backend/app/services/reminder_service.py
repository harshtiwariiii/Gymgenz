"""Reminders the daily job writes for the desk to send, and for the member to read in the app.

    renewal   7, 3 and 1 day before a membership ends      key renewal:<membership>:<end date>:<days>
    dues      3, 10 and 30 days after a bill was made       key dues:<invoice>:<days>
    missing   14 days without a visit, once per absence     key missing:<member>:<last visit>

A reminder nobody has sent yet is taken back once it is no longer true: the member renewed,
paid, sent a UPI payment the desk has yet to check, froze the plan, or came in. Asking someone
for money they already paid is the fastest way to lose them. It comes back if it is true again
(the payment wasn't found), unless somebody chose to skip it.
"""

from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import models
from app.core.saas import has_feature
from app.core.timeutils import gym_date, gym_day_bounds_utc, gym_today
from app.repositories.domain import MembershipRepository
from app.services.claim_service import waiting_by_invoice, waiting_for_a_plan
from app.services.messaging import DUES_TEMPLATES, MISSING_TEMPLATES, renewal_text, rupees

RENEWAL_DAYS = (7, 3, 1)
DUES_DAYS = (3, 10, 30)
MISSING_AFTER_DAYS = 14
MISSING_UNTIL_DAYS = 45  # someone gone longer has left; one more message won't help
WITHDRAWN = "withdrawn"  # taken back by the job; "dismissed" is a person's choice and stays

Note = models.Notification


class ReminderService:
    def __init__(self, db: Session, gym: models.Gym):
        self.db, self.gym = db, gym
        self.today = gym_today(gym.timezone)
        self.whatsapp = has_feature(gym, "whatsapp_reminders")

    def run(self) -> int:
        """Returns how many new reminders were written."""
        wanted = [*self._renewals(), *self._dues(), *self._missing()]
        self._take_back({w["key"] for w in wanted})
        return sum(self._write(**w) for w in wanted)

    def _text(self, templates: dict, **values) -> str:
        return templates.get(self.gym.language, templates["en"]).format(gym=self.gym.name, **values)

    def _renewals(self):
        """One reminder per plan that ends within a week: the latest step it has reached, with
        the days left today. The end date is in the key, so a freeze starts the steps again."""
        paid = waiting_for_a_plan(self.db, self.gym.id)
        for ms in MembershipRepository(self.db).expiring_between(self.gym.id, self.today, self.today + timedelta(days=RENEWAL_DAYS[0])):
            if ms.member.status != "active" or ms.member_id in paid:
                continue
            left = (ms.expiry_date - self.today).days
            step = min(d for d in RENEWAL_DAYS if d >= left)
            yield {
                "key": f"renewal:{ms.id}:{ms.expiry_date}:{step}", "member": ms.member, "kind": "membership_expiry",
                "title": f"Renewal due in {left} day{'s' if left > 1 else ''}" if left else "Renewal due today",
                "message": renewal_text(self.gym, ms.member.name, ms.plan.name, ms.expiry_date, self.today),
            }

    def _dues(self):
        """One reminder per bill: the latest step it has reached."""
        invoice = models.Invoice
        sent = waiting_by_invoice(self.db, self.gym.id)
        rows = self.db.scalars(select(invoice).where(
            invoice.gym_id == self.gym.id, invoice.status.in_(("pending", "partial")), invoice.due_amount > 0,
            invoice.issued_on <= self.today - timedelta(days=DUES_DAYS[0])))
        for inv in rows:
            due = Decimal(inv.due_amount) - sent.get(inv.id, 0)
            if inv.member.status != "active" or due <= 0:
                continue
            step = max(d for d in DUES_DAYS if (self.today - inv.issued_on).days >= d)
            yield {
                "key": f"dues:{inv.id}:{step}", "member": inv.member, "kind": "payment_due", "title": f"Rs {rupees(due)} due",
                "message": self._text(DUES_TEMPLATES, name=inv.member.name, due=rupees(due), what=inv.description or inv.invoice_number),
            }

    def missing(self, until_days: int | None = MISSING_UNTIL_DAYS) -> list[tuple[models.Member, date]]:
        """Members with a running plan who used to come. Someone never scanned in is left out:
        the gym may not use check-in, and then everyone would look missing. With the last visit's day."""
        visit, member = models.AttendanceRecord, models.Member
        last = (
            select(visit.member_id, func.max(visit.check_in_time).label("at"))
            .where(visit.gym_id == self.gym.id).group_by(visit.member_id).subquery()
        )
        newest = gym_day_bounds_utc(self.gym.timezone, self.today - timedelta(days=MISSING_AFTER_DAYS))[1]
        stmt = (
            select(member, last.c.at).join(last, last.c.member_id == member.id)
            .where(member.gym_id == self.gym.id, member.status == "active", last.c.at < newest, self._training_now())
        )
        if until_days is not None:
            stmt = stmt.where(last.c.at >= gym_day_bounds_utc(self.gym.timezone, self.today - timedelta(days=until_days))[0])
        return [(m, gym_date(self.gym.timezone, at)) for m, at in self.db.execute(stmt)]

    def _missing(self):
        for m, day in self.missing():
            yield {
                "key": f"missing:{m.id}:{day}", "member": m, "kind": "missing_member", "title": f"No visit since {day.strftime('%d %b')}",
                "message": self._text(MISSING_TEMPLATES, name=m.name, date=day.strftime("%d %b")),
            }

    def _training_now(self):
        """True in SQL for a member whose plan is running today and not on hold."""
        M = models.Membership
        frozen = M.frozen_from.is_not(None) & (M.frozen_from <= self.today) & (M.frozen_until >= self.today)
        return select(M.id).where(
            M.gym_id == self.gym.id, M.member_id == models.Member.id, M.status == "active", M.start_date <= self.today, M.expiry_date >= self.today,
            ~func.coalesce(frozen, False)).exists()

    def _take_back(self, still_true: set[str]) -> None:
        """Unsent reminders of ours that no longer hold, or that a later step replaces."""
        for prefix in ("renewal:", "dues:", "missing:"):
            for note in self.db.scalars(select(Note).where(Note.gym_id == self.gym.id, Note.status == "pending", Note.dedupe_key.like(f"{prefix}%"))):
                if note.dedupe_key not in still_true:
                    note.status = WITHDRAWN
        self.db.commit()

    def _write(self, key: str, member: models.Member, kind: str, title: str, message: str) -> int:
        existing = self.db.scalar(select(Note).where(Note.dedupe_key == key))
        if existing:
            if existing.status == WITHDRAWN or (existing.status == "pending" and existing.message != message):
                # True again, one day less to go, or part of the bill was paid since.
                existing.status, existing.title, existing.message = "pending", title, message
                self.db.commit()
            return 0
        self.db.add(Note(
            gym_id=self.gym.id, member_id=member.id, channel="whatsapp" if self.whatsapp and member.whatsapp_consent else "in_app",
            notification_type=kind, title=title, message=message, status="pending", dedupe_key=key,
        ))
        try:
            self.db.commit()
        except IntegrityError:  # another run wrote it first
            self.db.rollback()
            return 0
        return 1
