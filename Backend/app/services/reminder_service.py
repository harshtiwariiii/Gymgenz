"""Reminders the daily job writes for the desk to send, and for the member to read in the app.

    renewal   7, 3 and 1 day before a membership ends      key renewal:<membership>:<days>
    dues      3, 10 and 30 days after a bill was made       key dues:<invoice>:<days>
    missing   14 days without a visit, once per absence     key missing:<member>:<last visit>

A reminder nobody has sent yet is taken back once it is no longer true: the member renewed,
paid, or came in. Asking someone for money they already paid is the fastest way to lose them.
"""

from datetime import UTC, date, timedelta

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import models
from app.core.saas import has_feature
from app.core.timeutils import gym_day_bounds_utc, gym_today, gym_zone
from app.repositories.domain import MembershipRepository
from app.services.messaging import DUES_TEMPLATES, MISSING_TEMPLATES, RENEWAL_TEMPLATES, rupees

RENEWAL_DAYS = (7, 3, 1)
DUES_DAYS = (3, 10, 30)
MISSING_AFTER_DAYS = 14
MISSING_UNTIL_DAYS = 45  # someone gone longer has left; one more message won't help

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
        for days in RENEWAL_DAYS:
            for ms in MembershipRepository(self.db).expiring_on(self.gym.id, self.today + timedelta(days=days)):
                if ms.member.status == "active" and not self._renewed(ms):
                    s = "s" if days > 1 else ""
                    yield {
                        "key": f"renewal:{ms.id}:{days}", "member": ms.member, "kind": "membership_expiry", "title": f"Renewal due in {days} day{s}",
                        "message": self._text(RENEWAL_TEMPLATES, name=ms.member.name, plan=ms.plan.name, date=ms.expiry_date.strftime("%d %b %Y"), days=days, s=s),
                    }

    def _renewed(self, ms: models.Membership) -> bool:
        M = models.Membership
        return self.db.scalar(select(M.id).where(
            M.gym_id == self.gym.id, M.member_id == ms.member_id, M.status == "active", M.expiry_date > ms.expiry_date).limit(1)) is not None

    def _dues(self):
        """One reminder per bill: the latest step it has reached."""
        invoice = models.Invoice
        rows = self.db.scalars(select(invoice).where(
            invoice.gym_id == self.gym.id, invoice.status.in_(("pending", "partial")), invoice.due_amount > 0,
            invoice.issued_on <= self.today - timedelta(days=DUES_DAYS[0])))
        for inv in rows:
            if inv.member.status != "active":
                continue
            step = max(d for d in DUES_DAYS if (self.today - inv.issued_on).days >= d)
            yield {
                "key": f"dues:{inv.id}:{step}", "member": inv.member, "kind": "payment_due", "title": f"Rs {rupees(inv.due_amount)} due",
                "message": self._text(DUES_TEMPLATES, name=inv.member.name, due=rupees(inv.due_amount), what=inv.description or inv.invoice_number),
            }

    def missing(self) -> list[tuple[models.Member, date]]:
        """Members with a running plan who used to come. Someone never scanned in is left out:
        the gym may not use check-in, and then everyone would look missing. With the last visit's day."""
        visit, member = models.AttendanceRecord, models.Member
        last = (
            select(visit.member_id, func.max(visit.check_in_time).label("at"))
            .where(visit.gym_id == self.gym.id).group_by(visit.member_id).subquery()
        )
        newest = gym_day_bounds_utc(self.gym.timezone, self.today - timedelta(days=MISSING_AFTER_DAYS))[1]
        oldest = gym_day_bounds_utc(self.gym.timezone, self.today - timedelta(days=MISSING_UNTIL_DAYS))[0]
        rows = self.db.execute(
            select(member, last.c.at).join(last, last.c.member_id == member.id)
            .where(member.gym_id == self.gym.id, member.status == "active", last.c.at < newest, last.c.at >= oldest, self._training_now())
        ).all()
        return [(m, _local_date(at, self.gym.timezone)) for m, at in rows]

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
        """Unsent reminders of ours that no longer hold. A renewal reminder holds until its
        membership ends, so an older step stays only until the next one is written."""
        for prefix in ("renewal:", "dues:", "missing:"):
            rows = self.db.scalars(select(Note).where(Note.gym_id == self.gym.id, Note.status == "pending", Note.dedupe_key.like(f"{prefix}%")))
            for note in rows:
                if note.dedupe_key in still_true or (prefix == "renewal:" and self._renewal_holds(note.dedupe_key, still_true)):
                    continue
                note.status = "dismissed"
        self.db.commit()

    def _renewal_holds(self, key: str, still_true: set[str]) -> bool:
        ms_id = key.split(":")[1]
        ms = self.db.get(models.Membership, ms_id)
        replaced = any(k.startswith(f"renewal:{ms_id}:") for k in still_true)
        return ms is not None and ms.status == "active" and ms.expiry_date >= self.today and not replaced and not self._renewed(ms)

    def _write(self, key: str, member: models.Member, kind: str, title: str, message: str) -> int:
        existing = self.db.scalar(select(Note).where(Note.dedupe_key == key))
        if existing:
            if existing.status == "pending" and existing.message != message:
                existing.title, existing.message = title, message  # part of the bill was paid since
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


def _local_date(at, tz_name: str) -> date:
    return (at if at.tzinfo else at.replace(tzinfo=UTC)).astimezone(gym_zone(tz_name)).date()
