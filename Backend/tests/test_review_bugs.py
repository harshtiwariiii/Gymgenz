"""Bugs found by the review of 28 December 2026, one test (or more) for each."""

import itertools
import re
import threading
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import select

from app import models
from app.core.config import Settings
from app.core.database import SessionLocal, engine
from app.core.timeutils import gym_today
from app.services.reminder_service import ReminderService

API = "/api/v1"
TODAY = gym_today("Asia/Kolkata")
ROOT = Path(__file__).resolve().parents[2]
numbers = itertools.count(1)


def days(n: int) -> date:
    return TODAY + timedelta(days=n)


@pytest.fixture
def gym(client, make_gym):
    return make_gym(upi_id="reviewgym@upi")


def add(client, gym, name="Ravi"):
    r = client.post(f"{API}/members", headers=gym["headers"], json={"name": name, "mobile_number": f"97{next(numbers):08d}", "join_date": str(TODAY), "whatsapp_consent": True})
    assert r.status_code == 201, r.text
    return r.json()


def sell(client, gym, member, headers=None, plan_id=None, **dates):
    return client.post(f"{API}/memberships", headers=headers or gym["headers"], json={
        "member_id": member["id"], "plan_id": plan_id or gym["plans"]["Monthly"]["id"], **{k: str(v) for k, v in dates.items()}})


def sold(*args, **kwargs):
    r = sell(*args, **kwargs)
    assert r.status_code == 201, r.text
    return r.json()


def staff(client, gym, role="receptionist"):
    login = {"email": f"review-{next(numbers)}@example.com", "password": "review-pass-1"}
    assert client.post(f"{API}/users", headers=gym["headers"], json={"name": "Desk", "role": role, **login}).status_code == 201
    return {"Authorization": "Bearer " + client.post(f"{API}/auth/login", json=login).json()["access_token"]}


def app_login(client, gym, member):
    login = {"email": f"review-{next(numbers)}@example.com", "password": "review-pass-1"}
    assert client.post(f"{API}/members/{member['id']}/login", headers=gym["headers"], json=login).status_code == 201
    return {"Authorization": "Bearer " + client.post(f"{API}/auth/login", json=login).json()["access_token"]}


def remind(gym, day=TODAY):
    """What the daily job does for this gym, as if it were that day."""
    with SessionLocal() as db:
        service = ReminderService(db, db.get(models.Gym, gym["gym"]["id"]))
        service.today = day
        return service.run()


def notes(client, gym, kind, status="pending"):
    rows = client.get(f"{API}/notifications", headers=gym["headers"], params={"status": status, "limit": 200}).json()
    return [n for n in rows if n["notification_type"] == kind]


def pay(client, gym, member, amount="1000", day=TODAY, method="cash", **more):
    return client.post(f"{API}/payments", headers=gym["headers"], json={
        "member_id": member["id"], "amount": amount, "paid_amount": amount, "payment_date": str(day), "payment_method": method, **more})


def void(client, gym, payment, refunded=False):
    r = client.post(f"{API}/payments/{payment['id']}/void", headers=gym["headers"], json={"reason": "private note", "refunded": refunded})
    assert r.status_code == 200, r.text


def day_money(client, gym, day=TODAY):
    return client.get(f"{API}/payments/day", headers=gym["headers"], params={"day": str(day)}).json()


def summary(client, gym):
    return client.get(f"{API}/dashboard/summary", headers=gym["headers"]).json()


def freeze(client, gym, ms, n=20, **more):
    return client.post(f"{API}/memberships/{ms['id']}/freeze", headers=gym["headers"], json={"days": n, **{k: str(v) for k, v in more.items()}})


# 1. A freeze moves the end date, so its reminders move too -------------------------

def test_a_freeze_takes_back_the_reminder_with_the_old_date(client, gym):
    ms = sold(client, gym, add(client, gym), start_date=days(-23), expiry_date=days(7))
    remind(gym)
    assert len(notes(client, gym, "membership_expiry")) == 1
    assert freeze(client, gym, ms).json()["expiry_date"] == str(days(27))
    remind(gym)
    assert notes(client, gym, "membership_expiry") == []
    client.post(f"{API}/memberships/{ms['id']}/unfreeze", headers=gym["headers"])
    remind(gym)
    assert len(notes(client, gym, "membership_expiry")) == 1  # the old date is right again


def test_a_reminder_already_sent_does_not_stop_the_one_for_the_new_date(client, gym):
    ms = sold(client, gym, add(client, gym), start_date=days(-23), expiry_date=days(7))
    remind(gym)
    first = notes(client, gym, "membership_expiry")[0]
    client.patch(f"{API}/notifications/{first['id']}", headers=gym["headers"], json={"status": "sent"})
    freeze(client, gym, ms)
    remind(gym, days(20))
    fresh = notes(client, gym, "membership_expiry")
    assert len(fresh) == 1 and days(27).strftime("%d %b %Y") in fresh[0]["message"]


# 2. Nobody is chased for money they already sent -----------------------------------

def test_no_reminder_for_money_the_desk_still_has_to_check(client, gym):
    member = add(client, gym)
    sold(client, gym, member)
    me = app_login(client, gym, member)
    with SessionLocal() as db:
        invoice = db.scalar(select(models.Invoice).where(models.Invoice.member_id == member["id"]))
        invoice.issued_on = days(-4)
        db.commit()
        bill = invoice.id
    remind(gym)
    assert len(notes(client, gym, "payment_due")) == 1

    def send(amount):
        r = client.post(f"{API}/me/payment-claims", headers=me, json={"invoice_id": bill, "amount": amount, "reference": f"{600000000000 + next(numbers)}"})
        assert r.status_code == 201, r.text
        return r.json()

    def due_today():
        people = client.get(f"{API}/dashboard/today", headers=gym["headers"]).json()["people"]
        return [r["amount"] for p in people for r in p["reasons"] if r["kind"] == "due"]

    assert due_today() == ["999.00"]
    send("400")
    remind(gym)
    assert "Rs 599 " in notes(client, gym, "payment_due")[0]["message"] and due_today() == ["599.00"]
    rest = send("599")
    remind(gym)
    assert notes(client, gym, "payment_due") == [] and due_today() == []
    # The desk can't find the second one, so that part is due after all.
    client.post(f"{API}/payment-claims/{rest['id']}/reject", headers=gym["headers"], json={"reason": "Not in the bank"})
    remind(gym)
    assert "Rs 599 " in notes(client, gym, "payment_due")[0]["message"] and due_today() == ["599.00"]


def test_no_renewal_reminder_while_the_renewal_payment_is_checked(client, gym):
    member = add(client, gym)
    sold(client, gym, member, start_date=days(-28), expiry_date=days(2))
    me = app_login(client, gym, member)
    remind(gym)
    assert len(notes(client, gym, "membership_expiry")) == 1
    r = client.post(f"{API}/me/payment-claims", headers=me, json={"plan_id": gym["plans"]["Monthly"]["id"], "reference": f"{610000000000 + next(numbers)}"})
    assert r.status_code == 201, r.text
    remind(gym)
    assert notes(client, gym, "membership_expiry") == []
    assert client.get(f"{API}/dashboard/today", headers=gym["headers"]).json()["people"] == []


# 3. A refund belongs to the day it was given back -----------------------------------

def test_a_refund_leaves_the_day_it_was_paid_alone(client, gym):
    member = add(client, gym)
    paid = pay(client, gym, member, day=days(-1)).json()
    pay(client, gym, member, amount="300")
    void(client, gym, paid, refunded=True)
    before, now = day_money(client, gym, days(-1)), day_money(client, gym)
    assert (before["total"], before["by_method"], before["payments"], before["voided"], before["refunded"]) == ("1000.00", {"cash": "1000.00"}, 1, 0, "0.00")
    assert (now["total"], now["by_method"], now["payments"], now["voided"], now["refunded"]) == ("-700.00", {"cash": "-700.00"}, 1, 0, "1000.00")


def test_a_refund_comes_off_the_month_it_was_given_back(client, gym):
    member = add(client, gym)
    month_ago = TODAY.replace(day=1) - timedelta(days=1)
    void(client, gym, pay(client, gym, member, day=month_ago).json(), refunded=True)
    typo = pay(client, gym, member, amount="50", day=month_ago).json()
    void(client, gym, typo)
    before, now = client.get(f"{API}/reports/money?months=2", headers=gym["headers"]).json()["months"]
    assert (before["total"], now["total"], now["by_method"]) == ("1000.00", "-1000.00", {"cash": "-1000.00"})
    money = summary(client, gym)
    assert (money["revenue"], money["revenue_this_month"]) == ("0.00", "-1000.00")
    # The accountant's file adds up to the same, and still explains the refund when it is all this month shows.
    whole = client.get(f"{API}/reports/payments.csv?months=2", headers=gym["headers"]).content.decode("utf-8-sig").splitlines()[1:]
    assert [(line.split(",")[0], line.split(",")[3], line.split(",")[7]) for line in whole] == [
        (str(month_ago), "1000.00", "ok"), (str(month_ago), "50.00", "void"), (str(TODAY), "-1000.00", "refund")]
    this = client.get(f"{API}/reports/payments.csv?months=1", headers=gym["headers"]).content.decode("utf-8-sig").splitlines()[1:]
    assert len(this) == 1 and "refund" in this[0]


# 4. A longer plan for the same price is a discount too ------------------------------

def test_only_the_owner_picks_the_end_date(client, gym):
    member, desk = add(client, gym), staff(client, gym)
    refused = sell(client, gym, member, headers=desk, expiry_date=days(3650))
    assert refused.status_code == 403 and "owner" in refused.json()["detail"]
    assert sell(client, gym, member, headers=desk).status_code == 201
    assert sell(client, gym, add(client, gym), expiry_date=days(45)).status_code == 201


# 5. Production cookies are HTTPS-only -----------------------------------------------

def test_cookies_are_https_only_unless_local(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "x" * 40)
    monkeypatch.setenv("SEED_DEMO", "false")
    monkeypatch.setenv("COOKIE_SECURE", "")  # what docker compose passes when .env doesn't set it
    monkeypatch.setenv("APP_ENV", "prod")
    assert Settings().cookie_secure is True
    monkeypatch.setenv("APP_ENV", "dev")
    assert Settings().cookie_secure is False
    monkeypatch.setenv("APP_ENV", "prod")
    monkeypatch.setenv("COOKIE_SECURE", "false")
    with pytest.raises(RuntimeError, match="COOKIE_SECURE"):
        Settings().validate()


def test_compose_does_not_switch_secure_cookies_off():
    compose, example = (ROOT / name for name in ("docker-compose.yml", ".env.example"))
    if not compose.exists():
        pytest.skip("only the Backend folder is here")
    text = compose.read_text(encoding="utf-8")
    assert re.search(r"COOKIE_SECURE: \$\{COOKIE_SECURE:-\}", text) and "COOKIE_DOMAIN: ${COOKIE_DOMAIN:-}" in text
    assert re.search(r"^COOKIE_SECURE=$", example.read_text(encoding="utf-8"), re.M)


# 6. A bill nobody will pay can be closed --------------------------------------------

def test_the_owner_writes_off_a_bill(client, gym, gym_b):
    member = add(client, gym)
    ms = sold(client, gym, member, start_date=days(-60), expiry_date=days(-30))
    with SessionLocal() as db:
        db.get(models.Membership, ms["id"]).status = "expired"
        db.commit()
    bill = client.get(f"{API}/invoices", headers=gym["headers"], params={"member_id": member["id"]}).json()[0]["id"]
    pay(client, gym, member, amount="300", invoice_id=bill)
    url, why = f"{API}/invoices/{bill}/write-off", {"reason": "Moved to another city"}
    assert client.post(url, headers=staff(client, gym), json=why).status_code == 403
    assert client.post(url, headers=gym_b["headers"], json=why).status_code == 404
    assert client.post(url, headers=gym["headers"], json={"reason": " "}).status_code == 422
    r = client.post(url, headers=gym["headers"], json=why)
    assert r.status_code == 200, r.text
    assert (r.json()["status"], r.json()["due_amount"], r.json()["amount"]) == ("written_off", "0.00", "999.00")
    money = summary(client, gym)
    assert (money["dues_outstanding"], money["revenue"]) == ("0.00", "300.00")  # what was paid stays
    assert client.post(url, headers=gym["headers"], json=why).status_code == 409
    assert pay(client, gym, member, amount="100", invoice_id=bill).status_code == 409
    log = client.get(f"{API}/audit", headers=gym["headers"]).json()[0]
    assert log["action"] == "invoice.write_off" and "699" in log["detail"] and "another city" in log["detail"]


def test_a_bill_with_a_payment_to_check_is_not_written_off(client, gym):
    member = add(client, gym)
    sold(client, gym, member)
    me = app_login(client, gym, member)
    bill = client.get(f"{API}/me/billing", headers=me).json()["invoices"][0]["id"]
    assert client.post(f"{API}/me/payment-claims", headers=me, json={"invoice_id": bill, "reference": f"{620000000000 + next(numbers)}"}).status_code == 201
    r = client.post(f"{API}/invoices/{bill}/write-off", headers=gym["headers"], json={"reason": "No answer"})
    assert r.status_code == 409 and "UPI" in r.json()["detail"]


# 7. Money can't arrive tomorrow -----------------------------------------------------

def test_a_payment_date_in_the_future_is_refused(client, gym):
    member = add(client, gym)
    assert pay(client, gym, member, day=days(1)).status_code == 422
    part = client.post(f"{API}/payments", headers=gym["headers"], json={
        "member_id": member["id"], "amount": "500", "paid_amount": "200", "payment_date": str(TODAY), "payment_method": "cash"}).json()
    late = {"paid_amount": "300", "payment_method": "cash"}
    assert client.post(f"{API}/payments/{part['id']}/settle", headers=gym["headers"], json={**late, "payment_date": str(days(1))}).status_code == 422
    assert client.post(f"{API}/payments/{part['id']}/settle", headers=gym["headers"], json={**late, "payment_date": str(TODAY)}).status_code == 201
    assert summary(client, gym)["revenue_this_month"] == "500.00"


# 8. The dashboard counts the right people -------------------------------------------

def test_a_new_member_is_not_missing_yet(client, gym):
    def visited(member, days_ago):
        at = datetime.now(UTC) - timedelta(days=days_ago)
        with SessionLocal() as db:
            db.add(models.AttendanceRecord(gym_id=gym["gym"]["id"], member_id=member["id"], check_in_time=at, check_out_time=at))
            db.commit()

    new = add(client, gym, "New")
    sold(client, gym, new)
    assert summary(client, gym)["inactive_members"] == 0
    for name, ago in (("Regular", 1), ("Quiet", 20), ("Long gone", 60)):
        m = add(client, gym, name)
        sold(client, gym, m, start_date=days(-90), expiry_date=days(60))
        visited(m, ago)
    left = add(client, gym, "Plan over")
    visited(left, 30)
    assert summary(client, gym)["inactive_members"] == 2  # Quiet and Long gone


def test_someone_who_renewed_is_not_ending_soon(client, gym):
    renewed, other = add(client, gym, "Renewed"), add(client, gym, "Other")
    for m in (renewed, other):
        sold(client, gym, m, start_date=days(-25), expiry_date=days(5))
    assert summary(client, gym)["expiring_memberships"] == 2
    sold(client, gym, renewed)
    assert summary(client, gym)["expiring_memberships"] == 1
    rows = client.get(f"{API}/memberships?expiring_within_days=7", headers=gym["headers"]).json()
    assert [r["member_name"] for r in rows] == ["Other"]


# 9. An unsent reminder counts the days down -----------------------------------------

def test_an_unsent_reminder_says_the_days_left_today(client, gym):
    sold(client, gym, add(client, gym), start_date=days(-23), expiry_date=days(7))
    said = {}
    for passed in range(8):
        remind(gym, days(passed))
        rows = notes(client, gym, "membership_expiry")
        assert len(rows) == 1, passed
        said[passed] = (rows[0]["title"], rows[0]["message"])
    assert "7 days left" in said[0][1] and "5 days left" in said[2][1] and "(1 day left)" in said[6][1]
    assert said[2][0] == "Renewal due in 5 days" and said[7][0] == "Renewal due today" and "ends today" in said[7][1]
    remind(gym, days(8))
    assert notes(client, gym, "membership_expiry") == []


# 10. A cancelled entry gives the member their reference back --------------------------

def test_a_cancelled_upi_payment_can_be_sent_again(client, gym):
    member = add(client, gym)
    sold(client, gym, member)
    me = app_login(client, gym, member)
    bill = client.get(f"{API}/me/billing", headers=me).json()["invoices"][0]["id"]
    claim = {"invoice_id": bill, "reference": f"{630000000000 + next(numbers)}"}

    def confirmed():
        sent = client.post(f"{API}/me/payment-claims", headers=me, json=claim)
        assert sent.status_code == 201, sent.text
        return client.post(f"{API}/payment-claims/{sent.json()['id']}/confirm", headers=gym["headers"]).json()["payment"]

    void(client, gym, confirmed())
    shown = client.get(f"{API}/me/billing", headers=me).json()["claims"][0]
    assert shown["status"] == "rejected" and "private note" not in shown["reject_reason"]
    void(client, gym, confirmed(), refunded=True)
    # The money went back, so this reference pays for nothing any more.
    assert client.post(f"{API}/me/payment-claims", headers=me, json=claim).status_code == 409


# 11. Smaller ones ------------------------------------------------------------------

def test_a_free_plan_has_nothing_pending(client, gym):
    plan = client.post(f"{API}/membership-plans", headers=gym["headers"], json={"name": "Trial", "duration_months": 1, "price": "0"}).json()
    member = add(client, gym)
    sold(client, gym, member, plan_id=plan["id"])
    assert client.get(f"{API}/invoices", headers=gym["headers"], params={"member_id": member["id"]}).json()[0]["status"] == "paid"


def test_a_plan_can_not_be_frozen_before_it_starts(client, gym):
    ms = sold(client, gym, add(client, gym), start_date=days(20))
    assert freeze(client, gym, ms, 10).status_code == 422
    assert freeze(client, gym, ms, 10, start_date=days(19)).status_code == 422
    assert freeze(client, gym, ms, 10, start_date=days(20)).status_code == 200


def test_inactive_members_stay_inactive_after_export_and_import(client, gym, make_gym):
    member = add(client, gym)
    client.patch(f"{API}/members/{member['id']}", headers=gym["headers"], json={"status": "inactive"})
    text = client.get(f"{API}/reports/members.csv", headers=gym["headers"]).content.decode("utf-8")
    other = make_gym()
    assert client.post(f"{API}/members/import", headers=other["headers"], json={"text": text, "dry_run": False}).json()["ok"] == 1
    assert [m["status"] for m in client.get(f"{API}/members", headers=other["headers"]).json()] == ["inactive"]


# The two that were only suspected -----------------------------------------------------

@pytest.mark.skipif(engine.dialect.name != "postgresql", reason="SQLite has no row locks")
def test_two_desks_freezing_at_once_freeze_once(client, gym):
    ms = sold(client, gym, add(client, gym))
    codes = []
    threads = [threading.Thread(target=lambda: codes.append(freeze(client, gym, ms, 10).status_code)) for _ in range(6)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sorted(codes) == [200] + [409] * 5
    row = client.get(f"{API}/memberships", headers=gym["headers"]).json()[0]
    assert date.fromisoformat(row["expiry_date"]) == date.fromisoformat(ms["expiry_date"]) + timedelta(days=10)


def test_inside_now_lists_only_todays_open_visits(client, gym):
    member, early = add(client, gym), add(client, gym, "Early")
    client.post(f"{API}/attendance/check-in", headers=gym["headers"], json={"member_id": early["id"]})
    now = datetime.now(UTC)
    with SessionLocal() as db:
        db.add_all(models.AttendanceRecord(gym_id=gym["gym"]["id"], member_id=member["id"], check_in_time=now, check_out_time=now) for _ in range(120))
        db.add(models.AttendanceRecord(gym_id=gym["gym"]["id"], member_id=member["id"], check_in_time=now - timedelta(days=2)))
        db.commit()
    rows = client.get(f"{API}/attendance?inside=true", headers=gym["headers"]).json()
    assert [r["member_name"] for r in rows] == ["Early"]


# Found by the review of the fixes themselves --------------------------------------------

def test_a_refunded_reference_is_not_used_again(client, gym):
    member, ref = add(client, gym), f"{640000000000 + next(numbers)}"
    void(client, gym, pay(client, gym, member, method="upi", reference=ref).json(), refunded=True)
    assert pay(client, gym, member, method="upi", reference=ref).status_code == 409


def together(*actions):
    barrier = threading.Barrier(len(actions))

    def run(action):
        barrier.wait()
        action()

    threads = [threading.Thread(target=run, args=(a,)) for a in actions]
    [t.start() for t in threads]
    [t.join() for t in threads]


@pytest.mark.skipif(engine.dialect.name != "postgresql", reason="SQLite has no row locks")
def test_a_write_off_lines_up_with_claims_and_cancellations(client, gym):
    h, why = gym["headers"], {"reason": "Moved away"}
    for _ in range(12):
        member = add(client, gym)
        ms = sold(client, gym, member)
        me = app_login(client, gym, member)
        bill = client.get(f"{API}/me/billing", headers=me).json()["invoices"][0]["id"]
        claim = {"invoice_id": bill, "reference": f"{650000000000 + next(numbers)}"}
        together(lambda: client.post(f"{API}/invoices/{bill}/write-off", headers=h, json=why), lambda: client.post(f"{API}/me/payment-claims", headers=me, json=claim))  # noqa: B023
        waiting = [c for c in client.get(f"{API}/payment-claims", headers=h).json() if c["invoice_id"] == bill]
        status = client.get(f"{API}/invoices/{bill}", headers=h).json()["status"]
        assert (status, len(waiting)) in {("written_off", 0), ("pending", 1)}
        if waiting:
            client.post(f"{API}/payment-claims/{waiting[0]['id']}/reject", headers=h, json=why)
            codes = []
            together(lambda: codes.append(client.post(f"{API}/invoices/{bill}/write-off", headers=h, json=why).status_code),  # noqa: B023
                     lambda: client.post(f"{API}/memberships/{ms['id']}/cancel", headers=h, json=why))  # noqa: B023
            status = client.get(f"{API}/invoices/{bill}", headers=h).json()["status"]
            assert (codes[0], status) in {(200, "written_off"), (409, "void")}
