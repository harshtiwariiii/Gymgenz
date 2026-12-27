"""The member's home screen: early renewals, visits, streak, weigh-ins, strength, food."""

from datetime import UTC, date, datetime, timedelta

import pytest

from app import models
from app.core.database import SessionLocal
from app.core.timeutils import gym_today
from app.repositories.domain import MembershipRepository
from app.services.home_service import HomeService, next_weigh_in, pick_strength, visit_summary

API = "/api/v1"


def days(*ranges: tuple[date, date]) -> set[date]:
    return {date.fromordinal(n) for a, b in ranges for n in range(a.toordinal(), b.toordinal() + 1)}


VISITS = days((date(2026, 12, 21), date(2026, 12, 23)), (date(2026, 12, 14), date(2026, 12, 17)),
              (date(2026, 12, 7), date(2026, 12, 10)), (date(2026, 11, 30), date(2026, 12, 1)))


@pytest.fixture()
def member(client, make_gym):
    gym = make_gym()
    m = client.post(f"{API}/members", headers=gym["headers"], json={"name": "Renu", "mobile_number": "9000011111", "join_date": "2026-12-01"})
    assert m.status_code == 201, m.text
    plan = client.get(f"{API}/membership-plans", headers=gym["headers"]).json()[0]
    return {"headers": gym["headers"], "id": m.json()["id"], "qr": m.json()["qr_token"], "plan": plan["id"], "today": gym_today("Asia/Kolkata")}


def sell(client, m, **body):
    r = client.post(f"{API}/memberships", headers=m["headers"], json={"member_id": m["id"], "plan_id": m["plan"], **body})
    assert r.status_code == 201, r.text
    return r.json()


def member_login(client, auth, m) -> dict:
    email = f"home-{m['id'][:8]}@example.com"
    r = client.post(f"{API}/members/{m['id']}/login", headers=m["headers"], json={"email": email, "password": "home-pass-123"})
    assert r.status_code == 201, r.text
    return auth(email, "home-pass-123")


# --- Renewing early ------------------------------------------------------------

def test_early_renewal_stays_active_at_the_desk(client, auth, member):
    sell(client, member)
    second = sell(client, member)
    assert client.patch(f"{API}/gyms/me", headers=member["headers"], json={"block_expired_checkin": True}).status_code == 200
    r = client.post(f"{API}/attendance/check-in", headers=member["headers"], json={"qr_token": member["qr"]})
    assert r.status_code == 201, r.text
    assert (r.json()["membership_status"], r.json()["expiry_date"]) == ("active", second["expiry_date"])
    shown = client.get(f"{API}/me/profile", headers=member_login(client, auth, member)).json()["membership"]
    assert shown["start_date"] == str(member["today"]) and shown["expiry_date"] == second["expiry_date"]
    assert shown["days_left"] == (date.fromisoformat(second["expiry_date"]) - member["today"]).days


def test_a_gap_or_a_later_start_does_not_count(client, auth, member):
    t = member["today"]
    with SessionLocal() as db:
        row = db.get(models.Member, member["id"])

        def add(start: int, end: int) -> models.Membership:
            ms = models.Membership(gym_id=row.gym_id, member_id=row.id, plan_id=member["plan"], status="active",
                                   start_date=t + timedelta(days=start), expiry_date=t + timedelta(days=end))
            db.add(ms)
            db.commit()
            return ms

        repo = MembershipRepository(db)
        assert repo.on_day(row.gym_id, row.id, t) == (None, None)
        now, later = add(-5, 5), add(8, 40)
        assert repo.on_day(row.gym_id, row.id, t) == (now, now.expiry_date)
        later.start_date = t + timedelta(days=6)
        db.commit()
        assert repo.on_day(row.gym_id, row.id, t) == (now, later.expiry_date)
        now.frozen_from, now.frozen_until = t, t + timedelta(days=2)
        db.commit()
        home = HomeService(db).home(row.gym, row)
        assert home["membership_state"] == "frozen"
    login = member_login(client, auth, member)
    assert client.get(f"{API}/me/profile", headers=login).json()["membership"]["frozen_until"] == str(t + timedelta(days=2))
    with SessionLocal() as db:
        db.delete(db.get(models.Membership, now.id))
        db.commit()
    assert client.get(f"{API}/me/home", headers=login).json()["membership_state"] == "not_started"


def test_with_only_future_plans_the_nearest_one_counts(client, member):
    t = member["today"]
    near = sell(client, member, start_date=str(t + timedelta(days=5)), expiry_date=str(t + timedelta(days=20)))
    sell(client, member, start_date=str(t + timedelta(days=30)), expiry_date=str(t + timedelta(days=60)))
    with SessionLocal() as db:
        row = db.get(models.Member, member["id"])
        current, paid_until = MembershipRepository(db).on_day(row.gym_id, row.id, t)
        assert (current.id, str(paid_until)) == (near["id"], near["expiry_date"])


# --- The rules -----------------------------------------------------------------

@pytest.mark.parametrize(("today", "visits", "target", "streak", "month"), [
    (date(2026, 12, 23), VISITS, 4, 2, 12),
    (date(2026, 12, 24), VISITS | {date(2026, 12, 24)}, 4, 3, 13),
    (date(2026, 12, 23), VISITS, None, 4, 12),
    (date(2026, 12, 23), set(), 4, 0, 0),
])
def test_streak_and_month(today, visits, target, streak, month):
    got = visit_summary(visits, today, target)
    assert (got["streak_weeks"], got["days_this_month"]) == (streak, month)
    assert got["week_days"] == sorted(d for d in visits if d >= date(2026, 12, 21))


@pytest.mark.parametrize(("last", "goal", "expected"), [
    (None, None, date(2026, 12, 23)), (date(2026, 12, 20), None, date(2026, 12, 27)),
    (date(2026, 12, 20), "maintain", date(2026, 12, 27)), (date(2026, 12, 23), "lose", date(2026, 12, 26)),
    (date(2026, 12, 1), "gain", date(2026, 12, 23)),
])
def test_next_weigh_in(last, goal, expected):
    assert next_weigh_in(last, goal, date(2026, 12, 23)) == expected


def test_pick_strength():
    def lift(name: str, bests: list[int], sets: int = 3) -> dict:
        return {"exercise_id": name, "exercise_name": name, "first_e1rm_kg": bests[0], "latest_e1rm_kg": bests[-1],
                "weeks": [{"week_start": date(2026, 11, 2) + timedelta(weeks=i), "best_e1rm_kg": b, "sets": sets} for i, b in enumerate(bests)]}
    assert pick_strength([]) is None
    one = pick_strength([lift("Row", [50])])
    assert one["change_kg"] is None and one["steady"] is False
    assert pick_strength([lift("Row", [50, 60]), lift("Bench", [70, 71, 72])])["exercise_name"] == "Bench"
    assert pick_strength([lift("A", [50, 60]), lift("B", [50, 60], sets=5)])["exercise_name"] == "B"
    assert pick_strength([lift("Bench", [100, 104])])["steady"] is True
    up = pick_strength([lift("Bench", [100, 105])])
    assert (up["steady"], up["change_kg"], len(up["points"])) == (False, 5, 2)


# --- The endpoint --------------------------------------------------------------

def test_visits_use_the_gyms_day_and_only_this_member(client, member, monkeypatch):
    other = client.post(f"{API}/members", headers=member["headers"], json={"name": "Other", "mobile_number": "9000011112", "join_date": "2026-12-01"}).json()
    with SessionLocal() as db:
        row = db.get(models.Member, member["id"])
        for member_id, at in ((row.id, datetime(2026, 12, 22, 20, tzinfo=UTC)), (row.id, datetime(2026, 12, 23, 9, tzinfo=UTC)),
                              (other["id"], datetime(2026, 12, 21, 9, tzinfo=UTC))):
            db.add(models.AttendanceRecord(gym_id=row.gym_id, member_id=member_id, check_in_time=at))
        db.commit()
        monkeypatch.setattr("app.services.home_service.gym_today", lambda _tz: date(2026, 12, 23))
        home = HomeService(db).home(row.gym, row)
        # 20:00 UTC on the 22nd is already the 23rd in India.
        assert home["visits"]["week_days"] == [date(2026, 12, 23)]
        assert home["checked_in_at"] == datetime(2026, 12, 22, 20, tzinfo=UTC)


def test_new_member_and_access(client, auth, member):
    login = member_login(client, auth, member)
    r = client.get(f"{API}/me/home", headers=login)
    assert r.status_code == 200, r.text
    assert r.json() == {
        "today": str(member["today"]), "checked_in_at": None,
        "visits": {"total_days": 0, "week_days": [], "days_target": None, "streak_weeks": 0, "days_this_month": 0},
        "membership_state": "none", "weight": {"weight_kg": None, "logged_on": None, "next_on": str(member["today"])},
        "strength": None, "food": {"target_kcal": None, "eaten_kcal": "0"},
    }
    assert client.get(f"{API}/me/home", headers=member["headers"]).status_code == 403
    client.cookies.clear()
    assert client.get(f"{API}/me/home").status_code == 401


def test_demo_member_has_everything(client, auth):
    home = client.get(f"{API}/me/home", headers=auth("member@gymflow.example.com")).json()
    assert home["membership_state"] == "active"
    assert home["weight"]["weight_kg"] and home["food"]["target_kcal"]
    assert len(home["strength"]["points"]) >= 2


# --- "Has the desk checked me in yet?" (asked every few seconds) ---------------

@pytest.mark.parametrize(("at", "today", "counts"), [
    (datetime(2026, 12, 22, 19, 30, tzinfo=UTC), date(2026, 12, 23), True),   # 1:00 on the 23rd in India
    (datetime(2026, 12, 22, 19, 30, tzinfo=UTC), date(2026, 12, 22), False),
    (datetime(2026, 12, 23, 10, 0, tzinfo=UTC), date(2026, 12, 23), True),    # 15:30 the same day
    (datetime(2026, 12, 23, 18, 30, tzinfo=UTC), date(2026, 12, 23), False),  # midnight: already the 24th
])
def test_checked_in_today_uses_the_gyms_day(client, member, at, today, counts):
    with SessionLocal() as db:
        row = db.get(models.Member, member["id"])
        db.add(models.AttendanceRecord(gym_id=row.gym_id, member_id=row.id, check_in_time=at))
        db.commit()
        assert HomeService(db).checked_in_at(row.gym, row, today) == (at if counts else None)


def test_checked_in_is_only_about_the_member_who_asks(client, auth, member, gym_b):
    login = member_login(client, auth, member)
    url = f"{API}/me/checked-in"
    other = client.post(f"{API}/members", headers=member["headers"], json={"name": "Other", "mobile_number": "9000011113", "join_date": "2026-12-01"}).json()
    for headers, qr in ((member["headers"], other["qr_token"]), (gym_b["headers"], gym_b["member"]["qr_token"])):
        assert client.post(f"{API}/attendance/check-in", headers=headers, json={"qr_token": qr}).status_code == 201
    r = client.get(url, headers=login)
    assert (r.status_code, r.json()) == (200, {"checked_in_at": None})
    mine = client.post(f"{API}/attendance/check-in", headers=member["headers"], json={"qr_token": member["qr"]})
    assert mine.status_code == 201, mine.text
    got = client.get(url, headers=login).json()["checked_in_at"]
    assert got == client.get(f"{API}/me/home", headers=login).json()["checked_in_at"] and got.endswith("Z")
    assert client.get(url, headers=member["headers"]).status_code == 403
    client.cookies.clear()
    assert client.get(url).status_code == 401
