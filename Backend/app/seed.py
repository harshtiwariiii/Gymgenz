from datetime import date, datetime, timedelta, timezone

from app import models
from app.core.database import Base, SessionLocal, engine
from app.core.security import hash_password


def run() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if db.query(models.User).filter(models.User.email == "owner@gymflow.example.com").first():
            return

        roles = {
            name: models.Role(name=name, description=f"{name} role")
            for name in ["super_admin", "gym_owner", "receptionist", "trainer", "member"]
        }
        db.add_all(roles.values())

        gym = models.Gym(
            name="GymFlow Demo Fitness",
            owner_name="Aarav Sharma",
            email="demo@gymflow.example.com",
            mobile="+91 90000 00000",
            address="MG Road, Bengaluru",
        )
        db.add(gym)
        db.flush()

        users = [
            models.User(gym_id=None, role=roles["super_admin"], name="Super Admin", email="admin@gymflow.example.com", password_hash=hash_password("password123")),
            models.User(gym_id=gym.id, role=roles["gym_owner"], name="Aarav Owner", email="owner@gymflow.example.com", password_hash=hash_password("password123")),
            models.User(gym_id=gym.id, role=roles["receptionist"], name="Riya Reception", email="reception@gymflow.example.com", password_hash=hash_password("password123")),
            models.User(gym_id=gym.id, role=roles["trainer"], name="Kabir Trainer", email="trainer@gymflow.example.com", password_hash=hash_password("password123")),
            models.User(gym_id=gym.id, role=roles["member"], name="Neha Member", email="member@gymflow.example.com", password_hash=hash_password("password123")),
        ]
        db.add_all(users)
        db.flush()

        plans = [
            models.MembershipPlan(gym_id=gym.id, name="Monthly", duration_months=1, price=1999),
            models.MembershipPlan(gym_id=gym.id, name="Quarterly", duration_months=3, price=5499),
            models.MembershipPlan(gym_id=gym.id, name="Half Yearly", duration_months=6, price=9999),
            models.MembershipPlan(gym_id=gym.id, name="Annual", duration_months=12, price=17999),
        ]
        db.add_all(plans)
        db.flush()

        members = [
            models.Member(gym_id=gym.id, user_id=users[-1].id, name="Neha Kapoor", mobile_number="+91 98765 11111", email="neha@example.com", address="Indiranagar", emergency_contact="+91 90000 11111", join_date=date.today() - timedelta(days=38), status="active"),
            models.Member(gym_id=gym.id, name="Rohan Mehta", mobile_number="+91 98765 22222", email="rohan@example.com", address="Koramangala", emergency_contact="+91 90000 22222", join_date=date.today() - timedelta(days=82), status="active"),
            models.Member(gym_id=gym.id, name="Sara Khan", mobile_number="+91 98765 33333", email="sara@example.com", address="HSR Layout", emergency_contact="+91 90000 33333", join_date=date.today() - timedelta(days=130), status="inactive"),
        ]
        db.add_all(members)
        db.flush()

        db.add_all(
            [
                models.Membership(gym_id=gym.id, member_id=members[0].id, plan_id=plans[0].id, start_date=date.today() - timedelta(days=22), expiry_date=date.today() + timedelta(days=8), status="active"),
                models.Membership(gym_id=gym.id, member_id=members[1].id, plan_id=plans[1].id, start_date=date.today() - timedelta(days=85), expiry_date=date.today() + timedelta(days=5), status="active"),
                models.Membership(gym_id=gym.id, member_id=members[2].id, plan_id=plans[0].id, start_date=date.today() - timedelta(days=50), expiry_date=date.today() - timedelta(days=20), status="expired"),
            ]
        )
        db.add_all(
            [
                models.AttendanceRecord(gym_id=gym.id, member_id=members[0].id, check_in_time=datetime.now(timezone.utc) - timedelta(hours=2), check_out_time=datetime.now(timezone.utc) - timedelta(hours=1), duration_minutes=61),
                models.Payment(gym_id=gym.id, member_id=members[0].id, amount=1999, paid_amount=1999, due_amount=0, payment_date=date.today() - timedelta(days=22), payment_method="UPI"),
                models.Payment(gym_id=gym.id, member_id=members[1].id, amount=5499, paid_amount=3000, due_amount=2499, payment_date=date.today() - timedelta(days=84), payment_method="Card"),
                models.Notification(gym_id=gym.id, member_id=members[1].id, notification_type="membership_expiry", title="Membership expiring soon", message="Your quarterly membership expires in 5 days.", status="pending"),
            ]
        )
        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    run()
    print("Seed data created.")
