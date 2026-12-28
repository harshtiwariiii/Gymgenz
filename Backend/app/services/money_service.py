"""The owner's money page: what came in each month, how it was paid, and which plans sell."""

from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import models
from app.core.timeutils import add_months, gym_today
from app.repositories.domain import PaymentRepository

CENT = Decimal("0.01")


class MoneyService:
    def __init__(self, db: Session):
        self.db = db
        self.payments = PaymentRepository(db)

    def day(self, gym: models.Gym, day: date | None) -> dict:
        today = gym_today(gym.timezone)
        day = day or today
        pay = models.Payment
        by_method, count, voided = {}, 0, 0
        for arrived, method, amount, n in self.db.execute(
            select(self.payments.came_in(), pay.payment_method, func.sum(pay.paid_amount), func.count())
            .where(pay.gym_id == gym.id, pay.payment_date == day).group_by(self.payments.came_in(), pay.payment_method)
        ):
            if arrived:
                by_method[method] = Decimal(str(amount)).quantize(CENT)
                count += n
            else:
                voided += n
        # Money given back leaves the box today, whenever it came in.
        refunded = Decimal("0.00")
        for _, p in self.payments.refunds(gym, day, day):
            by_method[p.payment_method] = by_method.get(p.payment_method, Decimal("0.00")) - Decimal(p.paid_amount)
            refunded += Decimal(p.paid_amount)
        return {"day": day, "today": today, "total": sum(by_method.values(), Decimal("0.00")), "by_method": by_method, "payments": count, "voided": voided, "refunded": refunded}

    def report(self, gym: models.Gym, months: int) -> dict:
        today = gym_today(gym.timezone)
        first = add_months(today.replace(day=1), 1 - months)
        labels = [add_months(first, i).strftime("%Y-%m") for i in range(months)]
        totals = {m: {} for m in labels}
        joined = dict.fromkeys(labels, 0)
        pay, member, ms, plan = models.Payment, models.Member, models.Membership, models.MembershipPlan
        # Grouped by day in SQL and by month here: the same query runs on SQLite and PostgreSQL.
        for day, method, amount in self.db.execute(
            select(pay.payment_date, pay.payment_method, func.sum(pay.paid_amount))
            .where(pay.gym_id == gym.id, self.payments.came_in(), pay.payment_date >= first, pay.payment_date <= today).group_by(pay.payment_date, pay.payment_method)
        ):
            month = totals[day.strftime("%Y-%m")]
            month[method] = month.get(method, Decimal("0.00")) + Decimal(str(amount)).quantize(CENT)
        for day, p in self.payments.refunds(gym, first, today):
            month = totals[day.strftime("%Y-%m")]
            month[p.payment_method] = month.get(p.payment_method, Decimal("0.00")) - Decimal(p.paid_amount)
        for day, n in self.db.execute(
            select(member.join_date, func.count()).where(member.gym_id == gym.id, member.join_date >= first, member.join_date <= today).group_by(member.join_date)
        ):
            joined[day.strftime("%Y-%m")] += n
        active = dict(self.db.execute(
            select(ms.plan_id, func.count(ms.member_id.distinct()))
            .where(ms.gym_id == gym.id, ms.status == "active", ms.start_date <= today, ms.expiry_date >= today).group_by(ms.plan_id)).all())
        sold = dict(self.db.execute(
            select(ms.plan_id, func.count()).join(models.Invoice, models.Invoice.membership_id == ms.id)
            .where(ms.gym_id == gym.id, ms.status != "cancelled", models.Invoice.issued_on > today - timedelta(days=90)).group_by(ms.plan_id)).all())
        plans = self.db.execute(select(plan.id, plan.name, plan.is_active).where(plan.gym_id == gym.id).order_by(plan.duration_months, plan.price)).all()
        return {
            "months": [{"month": m, "total": sum(by.values(), Decimal("0.00")), "by_method": by, "joined": joined[m]} for m, by in totals.items()],
            "plans": [{"plan_id": i, "name": n, "active_members": active.get(i, 0), "sold_90_days": sold.get(i, 0)}
                      for i, n, on in plans if on or active.get(i) or sold.get(i)],
        }
