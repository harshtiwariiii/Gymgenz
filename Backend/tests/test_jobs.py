from datetime import timedelta

from sqlalchemy import func, select

from app import models
from app.core.database import SessionLocal
from app.core.timeutils import gym_today
from app.jobs import daily

API = "/api/v1"


def _count(db, model, *where):
    return db.scalar(select(func.count()).select_from(model).where(*where))


def test_b4_dashboard_get_does_not_write(client, auth):
    db = SessionLocal()
    gym = db.scalar(select(models.Gym).where(models.Gym.name == "GymFlow Demo Fitness"))
    member = db.scalar(select(models.Member).where(models.Member.gym_id == gym.id, models.Member.name == "Rohan Mehta"))
    plan = db.scalar(select(models.MembershipPlan).where(models.MembershipPlan.gym_id == gym.id))
    today = gym_today(gym.timezone)
    lapsed = models.Membership(gym_id=gym.id, member_id=member.id, plan_id=plan.id, start_date=today - timedelta(days=40), expiry_date=today - timedelta(days=2), status="active")
    db.add(lapsed)
    db.commit()
    lapsed_id = lapsed.id
    db.close()

    client.get(f"{API}/dashboard/summary", headers=auth())
    db = SessionLocal()
    assert db.get(models.Membership, lapsed_id).status == "active"  # GET changed nothing
    db.close()

    daily.run()
    db = SessionLocal()
    assert db.get(models.Membership, lapsed_id).status == "expired"  # the job did it
    db.close()


def test_daily_job_reminders_are_idempotent():
    db = SessionLocal()
    gym = db.scalar(select(models.Gym).where(models.Gym.name == "GymFlow Demo Fitness"))
    # Someone with no later membership: a member who already renewed gets no reminder.
    member = models.Member(gym_id=gym.id, name="Renuka Due", mobile_number="9876512345", join_date=gym_today(gym.timezone), whatsapp_consent=True)
    db.add(member)
    db.flush()
    plan = db.scalar(select(models.MembershipPlan).where(models.MembershipPlan.gym_id == gym.id))
    today = gym_today(gym.timezone)
    ms = models.Membership(gym_id=gym.id, member_id=member.id, plan_id=plan.id, start_date=today, expiry_date=today + timedelta(days=3), status="active")
    db.add(ms)
    db.commit()
    key = f"renewal:{ms.id}:{ms.expiry_date}:3"
    db.close()

    daily.run()
    daily.run()
    db = SessionLocal()
    assert _count(db, models.Notification, models.Notification.dedupe_key == key) == 1
    n = db.scalar(select(models.Notification).where(models.Notification.dedupe_key == key))
    assert n.channel == "whatsapp"  # Renuka consented to WhatsApp
    assert "3 days left" in n.message
    db.close()


def test_notifications_carry_whatsapp_links(client, auth):
    rows = client.get(f"{API}/notifications", headers=auth()).json()
    linked = [r for r in rows if r["whatsapp_link"]]
    assert linked and linked[0]["whatsapp_link"].startswith("https://wa.me/91")
