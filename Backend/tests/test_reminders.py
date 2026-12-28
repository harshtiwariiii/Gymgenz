"""Reminders the daily job writes, the ones it takes back, and WhatsApp receipts."""

from datetime import UTC, datetime, timedelta
from urllib.parse import unquote

import pytest
from sqlalchemy import select

from app import models
from app.core.database import SessionLocal
from app.core.timeutils import gym_today
from app.jobs import daily

API = "/api/v1"


@pytest.fixture
def gym(client, make_gym):
    g = make_gym()
    member = client.post(f"{API}/members", headers=g["headers"], json={
        "name": "Vikas", "mobile_number": "9811144444", "join_date": "2026-01-01", "whatsapp_consent": True}).json()
    return {**g, "member": member}


def sell(client, gym, start_days_ago=0, plan="Monthly", age=0):
    start = (gym_today("Asia/Kolkata") - timedelta(days=start_days_ago)).isoformat()
    ms = client.post(f"{API}/memberships", headers=gym["headers"], json={"member_id": gym["member"]["id"], "plan_id": gym["plans"][plan]["id"], "start_date": start}).json()
    with SessionLocal() as db:
        invoice = db.scalar(select(models.Invoice).where(models.Invoice.membership_id == ms["id"]))
        invoice.issued_on = gym_today("Asia/Kolkata") - timedelta(days=age)
        db.commit()
        return ms, invoice.id


def pay(client, gym, invoice_id, amount, **more):
    r = client.post(f"{API}/payments", headers=gym["headers"], json={
        "member_id": gym["member"]["id"], "invoice_id": invoice_id, "amount": amount, "paid_amount": amount,
        "payment_date": gym_today("Asia/Kolkata").isoformat(), "payment_method": "cash", **more})
    assert r.status_code == 201, r.text
    return r.json()


def notes(client, gym, kind, status="pending"):
    rows = client.get(f"{API}/notifications", headers=gym["headers"], params={"status": status, "limit": 200}).json()
    return [n for n in rows if n["notification_type"] == kind]


def visit(gym, days_ago):
    with SessionLocal() as db:
        at = datetime.now(UTC) - timedelta(days=days_ago)
        db.add(models.AttendanceRecord(gym_id=gym["gym"]["id"], member_id=gym["member"]["id"], check_in_time=at, check_out_time=at + timedelta(minutes=5), duration_minutes=5))
        db.commit()


def test_dues_are_reminded_in_steps_and_dropped_when_paid(client, gym):
    _, invoice = sell(client, gym, age=2)
    daily.run()
    assert notes(client, gym, "payment_due") == []  # two days is not late
    with SessionLocal() as db:
        db.get(models.Invoice, invoice).issued_on = gym_today("Asia/Kolkata") - timedelta(days=4)
        db.commit()
    pay(client, gym, invoice, "400")
    daily.run()
    daily.run()
    rows = notes(client, gym, "payment_due")
    assert len(rows) == 1 and "Rs 599" in rows[0]["message"] and "wa.me/919811144444" in rows[0]["whatsapp_link"]
    with SessionLocal() as db:
        db.get(models.Invoice, invoice).issued_on = gym_today("Asia/Kolkata") - timedelta(days=40)
        db.commit()
    daily.run()
    rows = notes(client, gym, "payment_due")
    assert len(rows) == 1  # the newest step replaces the one nobody sent
    pay(client, gym, invoice, "599")
    daily.run()
    assert notes(client, gym, "payment_due") == []


def test_no_visit_for_two_weeks_once_per_absence(client, gym):
    sell(client, gym, start_days_ago=20)
    daily.run()
    assert notes(client, gym, "missing_member") == []  # never scanned in: this gym may not use check-in
    visit(gym, 15)
    daily.run()
    daily.run()
    rows = notes(client, gym, "missing_member")
    assert len(rows) == 1 and "Vikas" in rows[0]["message"]
    visit(gym, 0)
    daily.run()
    assert notes(client, gym, "missing_member") == []


def test_frozen_and_lapsed_members_are_not_called_missing(client, gym):
    ms, _ = sell(client, gym, start_days_ago=20)
    visit(gym, 16)
    client.post(f"{API}/memberships/{ms['id']}/freeze", headers=gym["headers"], json={"days": 10})
    daily.run()
    assert notes(client, gym, "missing_member") == []


def test_someone_who_already_renewed_is_not_told_to_renew(client, gym):
    ms, _ = sell(client, gym)
    with SessionLocal() as db:
        db.get(models.Membership, ms["id"]).expiry_date = gym_today("Asia/Kolkata") + timedelta(days=3)
        db.commit()
    daily.run()
    assert len(notes(client, gym, "membership_expiry")) == 1
    client.post(f"{API}/memberships", headers=gym["headers"], json={"member_id": gym["member"]["id"], "plan_id": gym["plans"]["Monthly"]["id"]})
    daily.run()
    assert notes(client, gym, "membership_expiry") == []
    with SessionLocal() as db:
        db.get(models.Membership, ms["id"]).expiry_date = gym_today("Asia/Kolkata") + timedelta(days=1)
        db.commit()
    daily.run()
    assert notes(client, gym, "membership_expiry") == []


def test_receipt_says_what_was_paid_and_what_is_left(client, gym, gym_b):
    ms, invoice = sell(client, gym)
    p = pay(client, gym, invoice, "400")
    r = client.get(f"{API}/payments/{p['id']}/receipt", headers=gym["headers"])
    assert r.status_code == 200, r.text
    text = r.json()["message"]
    assert "Rs 400" in text and "Rs 599" in text and gym["gym"]["name"] in text
    assert unquote(r.json()["whatsapp_link"].split("text=")[1]) == text
    assert client.get(f"{API}/payments/{p['id']}/receipt", headers=gym_b["headers"]).status_code == 404
    client.patch(f"{API}/gyms/me", headers=gym["headers"], json={"language": "hi"})
    client.patch(f"{API}/members/{gym['member']['id']}", headers=gym["headers"], json={"whatsapp_consent": False})
    hindi = client.get(f"{API}/payments/{p['id']}/receipt", headers=gym["headers"]).json()
    assert "रसीद" in hindi["message"] and hindi["whatsapp_link"] is None  # no consent, no WhatsApp
    client.post(f"{API}/payments/{p['id']}/void", headers=gym["headers"], json={"reason": "typed twice"})
    assert client.get(f"{API}/payments/{p['id']}/receipt", headers=gym["headers"]).status_code == 409
