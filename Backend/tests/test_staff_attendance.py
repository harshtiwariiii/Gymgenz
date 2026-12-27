"""Staff clock in and out; the owner reads the month and corrects it."""

import threading
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app import models
from app.core.database import SessionLocal, engine
from app.core.timeutils import gym_today
from app.jobs import daily

API = "/api/v1"
A = f"{API}/staff-attendance"


@pytest.fixture
def crew(client, make_gym, auth):
    """A fresh gym with a receptionist and a trainer."""
    gym = make_gym()
    people = {}
    for role in ("receptionist", "trainer"):
        email = f"{role}-{gym['gym']['id'][:8]}@example.com"
        r = client.post(f"{API}/users", headers=gym["headers"], json={"name": role.title(), "email": email, "password": "password123", "role": role})
        assert r.status_code == 201, r.text
        people[role] = {"id": r.json()["id"], "headers": auth(email)}
    return {**gym, **people}


def backdate(user_id: str, hours: float) -> None:
    with SessionLocal() as db:
        shift = db.scalar(select(models.StaffShift).where(models.StaffShift.user_id == user_id, models.StaffShift.ended_at.is_(None)))
        shift.started_at = datetime.now(UTC) - timedelta(hours=hours)
        db.commit()


def yesterday() -> str:
    return (gym_today("Asia/Kolkata") - timedelta(days=1)).isoformat()


def person(client, crew, role, month=None):
    board = client.get(A, headers=crew["headers"], params={"month": month} if month else None).json()
    return next(s for s in board["staff"] if s["user_id"] == crew[role]["id"])


def test_clock_in_and_out_twice_a_day(client, crew):
    h = crew["trainer"]["headers"]
    first = client.post(f"{A}/clock-in", headers=h).json()
    assert client.post(f"{A}/clock-in", headers=h).json()["id"] == first["id"]  # a second tap changes nothing
    assert person(client, crew, "trainer")["open_shift"]["id"] == first["id"]
    assert person(client, crew, "receptionist")["open_shift"] is None
    done = client.post(f"{A}/clock-out", headers=h).json()
    assert done["minutes"] == 1 and not done["missed_out"]
    assert client.post(f"{A}/clock-out", headers=h).status_code == 409
    again = client.post(f"{A}/clock-in", headers=h).json()
    assert again["id"] != first["id"]
    mine = client.get(f"{A}/me", headers=h).json()
    assert len(mine["shifts"]) == 2 and mine["days"] == 1 and mine["open_shift"]["id"] == again["id"]


def test_a_forgotten_shift_counts_the_day_but_no_hours(client, crew):
    h = crew["receptionist"]["headers"]
    client.post(f"{A}/clock-in", headers=h)
    backdate(crew["receptionist"]["id"], 17)
    assert client.get(f"{A}/me", headers=h).json()["open_shift"] is None  # not on duty for 17 hours
    assert client.post(f"{A}/clock-out", headers=h).status_code == 409
    daily.run()
    month = gym_today("Asia/Kolkata", datetime.now(UTC) - timedelta(hours=17)).strftime("%Y-%m")
    row = person(client, crew, "receptionist", month)
    assert (row["missed_outs"], row["minutes"], row["days"]) == (1, 0, 1)
    # The owner fills in the end. The day can roll over midnight, so set both times.
    shift = client.get(f"{A}/staff/{crew['receptionist']['id']}", headers=crew["headers"], params={"month": month}).json()[0]
    assert client.patch(f"{A}/shifts/{shift['id']}", headers=crew["headers"], json={"start": "06:00"}).status_code == 422
    fixed = client.patch(f"{A}/shifts/{shift['id']}", headers=crew["headers"], json={"day": yesterday(), "start": "06:00", "end": "11:30"})
    assert fixed.status_code == 200, fixed.text
    assert (fixed.json()["minutes"], fixed.json()["missed_out"], fixed.json()["source"]) == (330, False, "owner")


def test_clocking_in_after_forgetting_starts_a_new_shift(client, crew):
    h = crew["trainer"]["headers"]
    old = client.post(f"{A}/clock-in", headers=h).json()
    backdate(crew["trainer"]["id"], 20)
    new = client.post(f"{A}/clock-in", headers=h).json()
    assert new["id"] != old["id"]
    with SessionLocal() as db:
        assert db.get(models.StaffShift, old["id"]).missed_out is True


def test_owner_adds_changes_and_deletes_with_a_trace(client, crew):
    h, user_id = crew["headers"], crew["trainer"]["id"]
    body = {"user_id": user_id, "day": yesterday(), "start": "17:00", "end": "21:00"}
    made = client.post(f"{A}/shifts", headers=h, json=body)
    assert made.status_code == 201, made.text
    assert (made.json()["minutes"], made.json()["day"]) == (240, yesterday())
    assert made.json()["started_at"].endswith(("11:30:00Z", "11:30:00+00:00"))  # 17:00 in India
    assert client.post(f"{A}/shifts", headers=h, json={**body, "start": "20:00", "end": "22:00"}).status_code == 409  # overlaps
    assert client.post(f"{A}/shifts", headers=h, json={**body, "start": "21:00", "end": "22:00"}).status_code == 201  # back to back
    assert client.post(f"{A}/shifts", headers=h, json={**body, "start": "06:00", "end": "05:00"}).status_code == 422  # 23 hours
    future = (gym_today("Asia/Kolkata") + timedelta(days=1)).isoformat()
    assert client.post(f"{A}/shifts", headers=h, json={**body, "day": future}).status_code == 422
    url = f"{A}/shifts/{made.json()['id']}"
    assert client.patch(url, headers=h, json={"end": "20:30"}).json()["minutes"] == 210
    assert client.delete(url, headers=h).status_code == 204
    actions = [a["action"] for a in client.get(f"{API}/audit", headers=h).json()]
    assert {"staff_shift.add", "staff_shift.update", "staff_shift.delete"} <= set(actions)


def test_a_shift_past_midnight_belongs_to_the_day_it_started(client, crew):
    day = (gym_today("Asia/Kolkata") - timedelta(days=3)).isoformat()
    r = client.post(f"{A}/shifts", headers=crew["headers"], json={"user_id": crew["trainer"]["id"], "day": day, "start": "21:00", "end": "00:30"})
    assert (r.json()["day"], r.json()["minutes"]) == (day, 210)


def test_who_may_do_what(client, crew, auth, gym_b):
    owner, desk, trainer = crew["headers"], crew["receptionist"]["headers"], crew["trainer"]["headers"]
    assert client.get(A, headers=desk).status_code == 403
    assert client.post(f"{A}/shifts", headers=trainer, json={"user_id": crew["trainer"]["id"], "day": yesterday(), "start": "06:00", "end": "10:00"}).status_code == 403
    assert client.post(f"{A}/clock-in", headers=owner).status_code == 403
    assert client.post(f"{A}/clock-in", headers=auth("member@gymflow.example.com")).status_code == 403
    assert client.post(f"{A}/clock-in", headers={**crew["admin"], "X-Gym-Id": crew["gym"]["id"]}).status_code == 403
    # Another gym's owner sees none of it.
    shift = client.post(f"{A}/shifts", headers=owner, json={"user_id": crew["trainer"]["id"], "day": yesterday(), "start": "06:00", "end": "10:00"}).json()
    other = gym_b["headers"]
    assert client.get(f"{A}/staff/{crew['trainer']['id']}", headers=other).status_code == 404
    assert client.post(f"{A}/shifts", headers=other, json={"user_id": crew["trainer"]["id"], "day": yesterday(), "start": "11:00", "end": "12:00"}).status_code == 404
    assert client.patch(f"{A}/shifts/{shift['id']}", headers=other, json={"end": "09:00"}).status_code == 404
    assert client.delete(f"{A}/shifts/{shift['id']}", headers=other).status_code == 404
    assert crew["trainer"]["id"] not in [s["user_id"] for s in client.get(A, headers=other).json()["staff"]]
    assert client.get(A, headers=owner, params={"month": "12-2026"}).status_code == 422


@pytest.mark.skipif(engine.dialect.name != "postgresql", reason="SQLite writes one at a time")
def test_two_taps_at_once_make_one_shift(client, crew):
    barrier, seen = threading.Barrier(4), []

    def tap():
        barrier.wait()
        seen.append(client.post(f"{A}/clock-in", headers=crew["trainer"]["headers"]).json()["id"])

    threads = [threading.Thread(target=tap) for _ in range(4)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert len(seen) == 4 and len(set(seen)) == 1


def test_dates_far_outside_the_calendar_are_refused_not_a_crash(client, auth):
    h = auth("owner@gymflow.example.com")
    for month in ("0001-01", "9999-12"):
        assert client.get(f"{API}/staff-attendance?month={month}", headers=h).status_code == 422
    user = client.get(f"{API}/staff-attendance", headers=h).json()["staff"][0]["user_id"]
    for day in ("0001-01-01", "9999-12-31"):
        r = client.post(f"{API}/staff-attendance/shifts", headers=h, json={"user_id": user, "day": day, "start": "22:00", "end": "02:00"})
        assert r.status_code == 422, r.text


def test_a_time_with_an_offset_is_read_on_the_gyms_clock(client, auth):
    h = auth("owner@gymflow.example.com")
    user = client.get(f"{API}/staff-attendance", headers=h).json()["staff"][0]["user_id"]
    day = (gym_today("Asia/Kolkata") - timedelta(days=40)).isoformat()
    r = client.post(f"{API}/staff-attendance/shifts", headers=h, json={"user_id": user, "day": day, "start": "09:00", "end": "17:00:00+05:30"})
    assert r.status_code == 201 and r.json()["minutes"] == 480, r.text


def test_switching_a_login_off_ends_the_open_shift(client, crew):
    client.post(f"{A}/clock-in", headers=crew["trainer"]["headers"])
    user = person(client, crew, "trainer")["user_id"]
    backdate(user, 2)
    assert client.patch(f"{API}/users/{user}", headers=crew["headers"], json={"is_active": False}).status_code == 200
    row = person(client, crew, "trainer")
    assert row["open_shift"] is None and row["minutes"] == 120
