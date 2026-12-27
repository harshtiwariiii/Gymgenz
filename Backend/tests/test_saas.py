"""Plan features and limits are enforced (gap 3); gyms pay for a period that ends (gap 5);
audit trail (gap 6); CSV injection (gap 13)."""

from datetime import date, timedelta

import pytest

from app.core.timeutils import gym_today

API = "/api/v1"


@pytest.fixture(scope="module")
def starter(client, auth):
    """A gym on the free Starter plan."""
    admin = auth("admin@gymflow.example.com")
    r = client.post(f"{API}/gyms/onboard", headers=admin, json={
        "name": "Starter Gym", "owner_name": "Sona Owner", "email": "starter-gym@example.com", "mobile": "+91 90000 22222",
        "owner_email": "starter-owner@example.com", "owner_password": "starter-pass-1", "upi_id": "starter@upi"})
    assert r.status_code == 201, r.text
    owner = auth("starter-owner@example.com", "starter-pass-1")
    member = client.post(f"{API}/members", headers=owner, json={"name": "Starter Sam", "mobile_number": "9333300001", "join_date": "2026-12-01", "whatsapp_consent": True}).json()
    return {"gym": r.json(), "owner": owner, "member": member, "admin": admin}


def test_starter_plan_cannot_use_paid_features(client, starter):
    h, m = starter["owner"], starter["member"]
    upi = client.get(f"{API}/payments/upi-link?member_id={m['id']}&amount=500", headers=h)
    assert upi.status_code == 402 and "Basic" in upi.json()["detail"]
    assert client.get(f"{API}/reports/members.csv", headers=h).status_code == 402
    n = client.post(f"{API}/notifications", headers=h, json={"member_id": m["id"], "notification_type": "custom", "title": "Hi", "message": "Hello"}).json()
    assert n["whatsapp_link"] is None


def test_staff_logins_are_limited_by_plan(client, starter):
    h = starter["owner"]
    one = client.post(f"{API}/users", headers=h, json={"name": "Desk One", "email": "desk1@starter.example.com", "password": "desk-pass-1", "role": "receptionist"})
    assert one.status_code == 201
    two = client.post(f"{API}/users", headers=h, json={"name": "Trainer Two", "email": "t2@starter.example.com", "password": "desk-pass-2", "role": "trainer"})
    assert two.status_code == 402 and "1 staff login" in two.json()["detail"]


def test_paying_unlocks_features_until_the_end_date(client, starter, monkeypatch):
    from app.core.config import get_settings
    monkeypatch.setattr(get_settings(), "platform_upi_id", "gymflow@upi")
    gym_id, h, admin = starter["gym"]["id"], starter["owner"], starter["admin"]

    status = client.get(f"{API}/gyms/me/subscription", headers=h).json()
    assert status["tier"] == "free" and status["member_count"] == 1 and status["staff_limit"] == 1
    assert status["pay_links"]["basic"].startswith("upi://pay?pa=gymflow%40upi") and "am=299.00" in status["pay_links"]["basic"]

    paid = client.post(f"{API}/gyms/{gym_id}/subscription", headers=admin, json={"tier": "basic", "months": 1, "amount": "299", "paid_on": "2026-12-12", "reference": "SUB-STARTER-1"})
    assert paid.status_code == 201
    first_end = date.fromisoformat(paid.json()["valid_until"])
    assert client.get(f"{API}/payments/upi-link?member_id={starter['member']['id']}&amount=500", headers=h).status_code == 200

    # Paying again for the same plan adds the months after the current end date.
    again = client.post(f"{API}/gyms/{gym_id}/subscription", headers=admin, json={"tier": "basic", "months": 1, "amount": "299", "paid_on": "2026-12-12", "reference": "SUB-STARTER-2"})
    assert date.fromisoformat(again.json()["valid_until"]) > first_end + timedelta(days=27)
    dup = client.post(f"{API}/gyms/{gym_id}/subscription", headers=admin, json={"tier": "basic", "months": 1, "amount": "299", "paid_on": "2026-12-12", "reference": "SUB-STARTER-2"})
    assert dup.status_code == 409
    assert client.post(f"{API}/gyms/{gym_id}/subscription", headers=h, json={"tier": "pro", "months": 1, "amount": "1", "paid_on": "2026-12-12"}).status_code == 403


def test_a_lapsed_plan_falls_back_to_starter_and_the_daily_job_records_it(client, starter):
    from app import models
    from app.core.database import SessionLocal
    from app.jobs import daily
    gym_id, h = starter["gym"]["id"], starter["owner"]
    with SessionLocal() as db:
        gym = db.get(models.Gym, gym_id)
        gym.subscription_tier, gym.subscription_valid_until = "basic", gym_today("Asia/Kolkata") - timedelta(days=2)
        db.commit()
    # Even before the job runs, the lapsed plan no longer unlocks paid features.
    assert client.get(f"{API}/payments/upi-link?member_id={starter['member']['id']}&amount=5", headers=h).status_code == 402
    with SessionLocal() as db:
        result = daily.run_for_gym(db, db.get(models.Gym, gym_id))
        assert result["subscription_lapsed"] is True
        assert db.get(models.Gym, gym_id).subscription_tier == "free"
    log = client.get(f"{API}/audit", headers=h).json()
    assert any(e["action"] == "gym.subscription.lapsed" for e in log)


def test_audit_log_records_who_did_what(client, auth):
    owner, desk = auth(), auth("reception@gymflow.example.com")
    m = client.post(f"{API}/members", headers=desk, json={"name": "Audit Anil", "mobile_number": "9333300002", "join_date": "2026-12-01"}).json()
    client.delete(f"{API}/members/{m['id']}", headers=desk)
    entries = [e for e in client.get(f"{API}/audit?entity_type=member", headers=owner).json() if e["entity_id"] == m["id"]]
    assert [e["action"] for e in entries] == ["member.archive", "member.create"]
    assert all(e["actor_name"] == "Riya Reception" for e in entries)
    assert client.get(f"{API}/audit", headers=desk).status_code == 403


def test_csv_export_neutralises_formulas(client, auth):
    from app.api.routes.reports import csv_safe
    assert csv_safe("=HYPERLINK(\"http://evil\")") == "'=HYPERLINK(\"http://evil\")"
    assert csv_safe("+cmd|' /C calc'!A0") == "'+cmd|' /C calc'!A0" and csv_safe("@SUM(A1)") == "'@SUM(A1)"
    assert csv_safe("+91 98765 43210") == "+91 98765 43210" and csv_safe("Neha") == "Neha"
    admin = auth("admin@gymflow.example.com")
    client.post(f"{API}/gyms/onboard", headers=admin, json={
        "name": "Pro Gym", "owner_name": "Pari Owner", "email": "pro-gym@example.com", "mobile": "+91 90000 33333", "subscription_tier": "pro",
        "owner_email": "pro-owner@example.com", "owner_password": "pro-pass-123"})
    pro = auth("pro-owner@example.com", "pro-pass-123")
    client.post(f"{API}/members", headers=pro, json={"name": "=1+2", "mobile_number": "9333300003", "join_date": "2026-12-01"})
    csv = client.get(f"{API}/reports/members.csv", headers=pro)
    assert csv.status_code == 200 and "'=1+2" in csv.text
