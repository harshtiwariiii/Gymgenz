"""The owner's first question every morning: who should I talk to today?"""

from datetime import timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import models
from app.core.saas import has_feature
from app.core.timeutils import gym_today
from app.services.claim_service import waiting_by_invoice, waiting_for_a_plan
from app.services.messaging import DUES_TEMPLATES, ENDED_TEMPLATES, MISSING_TEMPLATES, renewal_text, rupees, whatsapp_link
from app.services.reminder_service import DUES_DAYS, ReminderService
from app.services.staff_attendance_service import StaffAttendanceService

SHOWN = 20
ENDED_DAYS = 14  # someone gone longer is the "missing" or old-member list, not today's work
ENDING_DAYS = 3
ORDER = {"ended": 0, "ending": 1, "due": 2, "missing": 3}


class TodayService:
    def __init__(self, db: Session, gym: models.Gym):
        self.db, self.gym, self.today = db, gym, gym_today(gym.timezone)

    def board(self) -> dict:
        people = self._people()
        count = lambda model, *where: int(self.db.scalar(select(func.count()).select_from(model).where(model.gym_id == self.gym.id, *where)) or 0)  # noqa: E731
        staff = StaffAttendanceService(self.db).board(self.gym, None)["staff"]
        return {
            "today": self.today, "people": people[:SHOWN], "people_total": len(people),
            "join_requests": count(models.JoinRequest),
            "payment_claims": count(models.PaymentClaim, models.PaymentClaim.status == "pending"),
            "on_duty": [{"user_id": s["user_id"], "name": s["name"], "role": s["role"], "since": s["open_shift"]["started_at"]} for s in staff if s["open_shift"]],
        }

    def _people(self) -> list[dict]:
        """One row per person, with every reason to talk to them. Ending and ended plans first:
        those are the people who leave if nobody asks."""
        reasons: dict[str, list[dict]] = {}
        for member_id, day in self._plans_to_renew():
            reasons.setdefault(member_id, []).append({"kind": "ended" if day < self.today else "ending", "on": day})
        for member_id, amount in self._late_dues():
            reasons.setdefault(member_id, []).append({"kind": "due", "amount": amount})
        for member, day in ReminderService(self.db, self.gym).missing():
            reasons.setdefault(member.id, []).append({"kind": "missing", "on": day})
        if not reasons:
            return []
        members = self.db.scalars(select(models.Member).where(
            models.Member.gym_id == self.gym.id, models.Member.id.in_(reasons), models.Member.status == "active"))
        whatsapp = has_feature(self.gym, "whatsapp_reminders")
        people = [{
            "member_id": m.id, "name": m.name, "mobile_number": m.mobile_number, "photo_id": m.photo_id, "reasons": reasons[m.id],
            "whatsapp_link": whatsapp_link(m.mobile_number, self._message(m, reasons[m.id][0])) if whatsapp and m.whatsapp_consent else None,
        } for m in members]
        return sorted(people, key=lambda p: (ORDER[p["reasons"][0]["kind"]], -len(p["reasons"]), p["name"].lower()))

    def _plans_to_renew(self):
        """Each member's last plan, when it ended lately or ends in a few days. Someone whose
        UPI payment for the next one waits for the desk is not asked again."""
        paid = waiting_for_a_plan(self.db, self.gym.id)
        ms = models.Membership
        last = func.max(ms.expiry_date)
        rows = self.db.execute(
            select(ms.member_id, last).where(ms.gym_id == self.gym.id, ms.status != "cancelled").group_by(ms.member_id)
            .having(last.between(self.today - timedelta(days=ENDED_DAYS), self.today + timedelta(days=ENDING_DAYS)))
        ).all()
        return [(member_id, day) for member_id, day in rows if member_id not in paid]

    def _late_dues(self):
        """What each member owes on old bills, less what they already sent by UPI."""
        inv = models.Invoice
        sent = waiting_by_invoice(self.db, self.gym.id)
        owed: dict[str, Decimal] = {}
        for invoice_id, member_id, due in self.db.execute(
            select(inv.id, inv.member_id, inv.due_amount).where(
                inv.gym_id == self.gym.id, inv.status.in_(("pending", "partial")), inv.due_amount > 0, inv.issued_on <= self.today - timedelta(days=DUES_DAYS[0]))
        ):
            left = Decimal(due) - sent.get(invoice_id, 0)
            if left > 0:
                owed[member_id] = owed.get(member_id, Decimal("0.00")) + left
        return list(owed.items())

    def _message(self, member: models.Member, reason: dict) -> str:
        def text(templates: dict, **values) -> str:
            return templates.get(self.gym.language, templates["en"]).format(name=member.name, gym=self.gym.name, **values)

        if reason["kind"] == "due":
            return text(DUES_TEMPLATES, due=rupees(reason["amount"]), what="your membership" if self.gym.language == "en" else "सदस्यता")
        day = reason["on"].strftime("%d %b %Y")
        if reason["kind"] == "missing":
            return text(MISSING_TEMPLATES, date=day)
        if reason["kind"] == "ended":
            return text(ENDED_TEMPLATES, date=day)
        return renewal_text(self.gym, member.name, "gym" if self.gym.language == "en" else "जिम", reason["on"], self.today)
