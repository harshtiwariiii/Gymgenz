"""Day-to-day correctness: visits, one dues ledger, voids and refunds, renew / cancel /
freeze, reminders members can read, QR rotation, fair plan changes, strength volume
and trend, a daily job that survives one bad gym, GST invoices, DPDP export/erase."""

from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace

from sqlalchemy import select, update

from app import models
from app.core.database import SessionLocal
from app.core.timeutils import gym_today

API = "/api/v1"


def today() -> date:
    return gym_today("Asia/Kolkata")


def _member(client, h, name="Test Member", mobile="9444400000"):
    r = client.post(f"{API}/members", headers=h, json={"name": name, "mobile_number": mobile, "join_date": str(today())})
    assert r.status_code == 201, r.text
    return r.json()


def _membership(client, g, member, plan="Monthly", **extra):
    r = client.post(f"{API}/memberships", headers=g["headers"], json={"member_id": member["id"], "plan_id": g["plans"][plan]["id"], **extra})
    assert r.status_code == 201, r.text
    return r.json()


def _dues(client, h) -> Decimal:
    return Decimal(client.get(f"{API}/dashboard/summary", headers=h).json()["dues_outstanding"])


# 3. Attendance --------------------------------------------------------------------

def test_a_visit_never_checked_out_does_not_swallow_the_next_day(client, make_gym):
    g = make_gym()
    h = g["headers"]
    m = _member(client, h, "Forgetful Farhan")
    first = client.post(f"{API}/attendance/check-in", headers=h, json={"qr_token": m["qr_token"]}).json()
    again = client.post(f"{API}/attendance/check-in", headers=h, json={"qr_token": m["qr_token"]}).json()
    assert again["id"] == first["id"]  # scanning twice the same day is one visit
    with SessionLocal() as db:
        rec = db.get(models.AttendanceRecord, first["id"])
        rec.check_in_time = rec.check_in_time - timedelta(days=1)
        db.commit()
    next_day = client.post(f"{API}/attendance/check-in", headers=h, json={"qr_token": m["qr_token"]}).json()
    assert next_day["id"] != first["id"]
    assert client.get(f"{API}/dashboard/summary", headers=h).json()["todays_attendance"] == 1
    old = next(a for a in client.get(f"{API}/attendance?member_id={m['id']}", headers=h).json() if a["id"] == first["id"])
    assert old["auto_closed"] is True and old["duration_minutes"] is None


def test_gym_can_refuse_expired_members_at_the_desk(client, make_gym):
    g = make_gym()
    h = g["headers"]
    m = _member(client, h, "Lapsed Lalit")
    assert client.post(f"{API}/attendance/check-in", headers=h, json={"qr_token": m["qr_token"]}).json()["membership_status"] == "none"
    client.patch(f"{API}/gyms/me", headers=h, json={"block_expired_checkin": True})
    blocked = client.post(f"{API}/attendance/check-in", headers=h, json={"qr_token": m["qr_token"]})
    assert blocked.status_code == 403 and "Renew" in blocked.json()["detail"]
    _membership(client, g, m)
    assert client.post(f"{API}/attendance/check-in", headers=h, json={"qr_token": m["qr_token"]}).json()["membership_status"] == "active"


# 4 + 5. One ledger, overpayment, voids ---------------------------------------------

def test_dues_include_unpaid_invoices_and_count_nothing_twice(client, make_gym):
    g = make_gym()
    h = g["headers"]
    m = _member(client, h, "Ledger Lata")
    assert _dues(client, h) == 0
    ms = _membership(client, g, m)  # Rs 999, nothing paid yet
    assert _dues(client, h) == Decimal("999")
    client.post(f"{API}/payments", headers=h, json={"member_id": m["id"], "membership_id": ms["id"], "amount": "999", "paid_amount": "400", "payment_date": str(today()), "payment_method": "cash"})
    assert _dues(client, h) == Decimal("599")  # once, on the invoice
    loose = client.post(f"{API}/payments", headers=h, json={"member_id": m["id"], "amount": "500", "paid_amount": "300", "payment_date": str(today()), "payment_method": "cash"}).json()
    assert _dues(client, h) == Decimal("799")  # + Rs 200 on a payment with no invoice
    assert Decimal(loose["due_amount"]) == 200


def test_void_and_refund_put_the_due_back_and_leave_revenue(client, make_gym):
    g = make_gym()
    h = g["headers"]
    m = _member(client, h, "Refund Rahul")
    ms = _membership(client, g, m)
    revenue = lambda: Decimal(client.get(f"{API}/dashboard/summary", headers=h).json()["revenue"])  # noqa: E731
    pay = client.post(f"{API}/payments", headers=h, json={"member_id": m["id"], "membership_id": ms["id"], "amount": "999", "paid_amount": "999", "payment_date": str(today()), "payment_method": "upi", "reference": "UPI-VOID-1"}).json()
    assert _dues(client, h) == 0 and revenue() == 999

    receptionist = client.post(f"{API}/users", headers=h, json={"name": "Desk Dev", "email": f"desk-{g['gym']['id'][:8]}@example.com", "password": "desk-pass-9", "role": "receptionist"})
    assert receptionist.status_code == 201
    desk = {"Authorization": "Bearer " + client.post(f"{API}/auth/login", json={"email": f"desk-{g['gym']['id'][:8]}@example.com", "password": "desk-pass-9"}).json()["access_token"]}
    assert client.post(f"{API}/payments/{pay['id']}/void", headers=desk, json={"reason": "typo"}).status_code == 403  # owner only

    voided = client.post(f"{API}/payments/{pay['id']}/void", headers=h, json={"reason": "Member moved city, money returned", "refunded": True})
    assert voided.status_code == 200
    assert voided.json()["status"] == "void" and voided.json()["refunded"] is True
    assert _dues(client, h) == Decimal("999") and revenue() == 0
    assert client.post(f"{API}/payments/{pay['id']}/void", headers=h, json={"reason": "again"}).status_code == 409
    actions = [a["action"] for a in client.get(f"{API}/audit", headers=h).json()]
    assert "payment.refund" in actions


def test_voiding_a_collection_puts_the_due_back_on_the_original(client, make_gym):
    g = make_gym()
    h = g["headers"]
    m = _member(client, h, "Collect Kiran")
    first = client.post(f"{API}/payments", headers=h, json={"member_id": m["id"], "amount": "800", "paid_amount": "300", "payment_date": str(today()), "payment_method": "cash"}).json()
    part = client.post(f"{API}/payments/{first['id']}/settle", headers=h, json={"paid_amount": "200", "payment_date": str(today()), "payment_method": "cash"}).json()
    assert _dues(client, h) == Decimal("300")
    assert client.post(f"{API}/payments/{first['id']}/void", headers=h, json={"reason": "wrong member"}).status_code == 409  # collections first
    client.post(f"{API}/payments/{part['id']}/void", headers=h, json={"reason": "cash not received"})
    assert _dues(client, h) == Decimal("500")


# 6. Renew, overlap, cancel, freeze ---------------------------------------------------

def test_renewal_starts_after_the_current_membership_and_overlaps_are_refused(client, make_gym):
    g = make_gym()
    m = _member(client, g["headers"], "Renew Ritu")
    first = _membership(client, g, m)
    assert first["start_date"] == str(today())
    renewal = _membership(client, g, m)  # no start date: renews
    assert renewal["start_date"] == str(date.fromisoformat(first["expiry_date"]) + timedelta(days=1))
    clash = client.post(f"{API}/memberships", headers=g["headers"], json={"member_id": m["id"], "plan_id": g["plans"]["Monthly"]["id"], "start_date": str(today() + timedelta(days=5))})
    assert clash.status_code == 409 and "renew from" in clash.json()["detail"]


def test_cancel_writes_off_the_rest_of_the_invoice(client, make_gym):
    g = make_gym()
    h = g["headers"]
    m = _member(client, h, "Cancel Chirag")
    ms = _membership(client, g, m, "Quarterly")  # Rs 2699
    client.post(f"{API}/payments", headers=h, json={"member_id": m["id"], "membership_id": ms["id"], "amount": "1000", "paid_amount": "1000", "payment_date": str(today()), "payment_method": "cash"})
    assert _dues(client, h) == Decimal("1699")
    r = client.post(f"{API}/memberships/{ms['id']}/cancel", headers=h, json={"reason": "Injury, doctor said rest"})
    assert r.status_code == 200 and r.json()["status"] == "cancelled"
    assert _dues(client, h) == 0
    invoice = client.get(f"{API}/invoices?member_id={m['id']}", headers=h).json()[0]
    assert invoice["status"] == "cancelled"
    assert client.post(f"{API}/memberships/{ms['id']}/cancel", headers=h, json={"reason": "again"}).status_code == 409
    assert all(x["id"] != ms["id"] for x in client.get(f"{API}/memberships?member_id={m['id']}", headers=h).json())
    fresh = _membership(client, g, m)  # a cancelled membership doesn't block a new one
    assert fresh["start_date"] == str(today())


def test_freeze_moves_the_end_date_and_unfreeze_gives_back_unused_days(client, make_gym):
    g = make_gym()
    h = g["headers"]
    m = _member(client, h, "Freeze Faiza")
    ms = _membership(client, g, m)
    end = date.fromisoformat(ms["expiry_date"])
    frozen = client.post(f"{API}/memberships/{ms['id']}/freeze", headers=h, json={"days": 10, "start_date": str(today() + timedelta(days=2))}).json()
    assert frozen["expiry_date"] == str(end + timedelta(days=10)) and frozen["frozen_until"] == str(today() + timedelta(days=11))
    assert client.post(f"{API}/memberships/{ms['id']}/freeze", headers=h, json={"days": 3}).status_code == 409
    back = client.post(f"{API}/memberships/{ms['id']}/unfreeze", headers=h).json()  # freeze hadn't started yet
    assert back["expiry_date"] == str(end) and back["frozen_from"] is None
    assert client.post(f"{API}/memberships/{ms['id']}/freeze", headers=h, json={"days": 91}).status_code == 422


def test_check_in_shows_a_frozen_membership(client, make_gym):
    g = make_gym()
    h = g["headers"]
    m = _member(client, h, "Paused Pooja")
    ms = _membership(client, g, m)
    client.post(f"{API}/memberships/{ms['id']}/freeze", headers=h, json={"days": 5})
    assert client.post(f"{API}/attendance/check-in", headers=h, json={"qr_token": m["qr_token"]}).json()["membership_status"] == "frozen"


# 7. Reminders reach the member ---------------------------------------------------------

def test_member_sees_and_reads_their_reminders(client, auth):
    member_h = auth("member@gymflow.example.com")
    owner = auth()
    me = client.get(f"{API}/me/profile", headers=member_h).json()["member"]
    client.post(f"{API}/notifications", headers=owner, json={"member_id": me["id"], "notification_type": "note", "title": "Holiday", "message": "Gym closed on Sunday"})
    mine = client.get(f"{API}/me/notifications", headers=member_h).json()
    note = next(n for n in mine if n["title"] == "Holiday")
    assert note["read_at"] is None
    assert client.post(f"{API}/me/notifications/{note['id']}/read", headers=member_h).json()["read_at"]
    others = client.get(f"{API}/notifications?limit=200", headers=owner).json()
    someone_else = next(n for n in others if n["member_id"] and n["member_id"] != me["id"])
    assert client.post(f"{API}/me/notifications/{someone_else['id']}/read", headers=member_h).status_code == 404


# 8. QR rotation ------------------------------------------------------------------------

def test_rotating_a_qr_card_kills_the_old_code(client, make_gym):
    g = make_gym()
    h = g["headers"]
    m = _member(client, h, "Rotate Rina")
    new = client.post(f"{API}/members/{m['id']}/qr/rotate", headers=h).json()
    assert new["qr_token"] != m["qr_token"]
    assert client.post(f"{API}/attendance/check-in", headers=h, json={"qr_token": m["qr_token"]}).status_code == 404
    assert client.post(f"{API}/attendance/check-in", headers=h, json={"qr_token": new["qr_token"]}).status_code == 201


# 9. Plan changes are fair --------------------------------------------------------------

def test_upgrading_keeps_the_value_of_paid_days(client, make_gym):
    g = make_gym("basic")  # paid Basic for one month from today
    with SessionLocal() as db:
        valid = db.get(models.Gym, g["gym"]["id"]).subscription_valid_until
    days_left = (valid - today()).days + 1
    r = client.post(f"{API}/gyms/{g['gym']['id']}/subscription", headers=g["admin"], json={"tier": "pro", "months": 1, "amount": "599", "paid_on": str(today())})
    credit = days_left * 299 // 599
    assert r.json()["credit_days"] == credit and credit > 0
    from app.core.timeutils import add_months
    assert r.json()["valid_until"] == str(add_months(today(), 1) - timedelta(days=1) + timedelta(days=credit))


def test_manual_and_signup_paid_tiers_always_end(client, make_gym):
    g = make_gym("free", subscription_tier="pro")
    assert g["gym"]["subscription_valid_until"] == str(today() + timedelta(days=13))  # 14-day trial
    gid = g["gym"]["id"]
    trial = client.patch(f"{API}/gyms/{gid}/tier?tier=basic", headers=g["admin"]).json()
    assert trial["subscription_valid_until"] is not None
    far = client.patch(f"{API}/gyms/{gid}/tier?tier=pro&valid_until={today() + timedelta(days=800)}", headers=g["admin"])
    assert far.status_code == 422
    assert client.patch(f"{API}/gyms/{gid}/tier?tier=free", headers=g["admin"]).json()["subscription_valid_until"] is None


# 10 + 11. Strength -----------------------------------------------------------------------

def test_bodyweight_sets_count_body_weight_in_volume(client, auth):
    from app.services.strength_service import build_progress
    ex = SimpleNamespace(name="Push-up", primary_muscle="chest", secondary_list=["triceps"])
    s = SimpleNamespace(exercise_id="pu", exercise=ex, performed_on=date(2026, 12, 7), weight_kg=Decimal("0"), load_kg=Decimal("70"), reps=10, e1rm_kg=Decimal("93.33"))
    exercises, _ = build_progress([s])
    week = exercises[0]["weeks"][0]
    assert week["volume_kg"] == Decimal("700.0") and week["top_weight_kg"] == Decimal("70.00")


def test_weekly_gain_follows_the_trend_not_the_first_week():
    from app.services.strength_service import build_progress
    ex = SimpleNamespace(name="Squat", primary_muscle="quads", secondary_list=[])
    bests = [Decimal("60"), Decimal("80"), Decimal("82"), Decimal("84"), Decimal("86")]  # week 1 was an easy deload
    sets = [SimpleNamespace(exercise_id="sq", exercise=ex, performed_on=date(2026, 11, 2) + timedelta(weeks=i), weight_kg=b, load_kg=b, reps=1, e1rm_kg=b) for i, b in enumerate(bests)]
    exercises, _ = build_progress(sets)
    gain = exercises[0]["avg_weekly_gain_kg"]
    assert gain == Decimal("5.60")  # least-squares slope; (86 - 60) / 4 would claim 6.50
    two = build_progress(sets[3:])[0][0]["avg_weekly_gain_kg"]
    assert two == Decimal("2.00")  # two weeks: same as last minus first


def test_logged_bodyweight_sets_store_the_load(client, auth):
    h = auth("member@gymflow.example.com")
    pushup = next(e for e in client.get(f"{API}/strength/exercises", headers=h).json() if e["equipment"] == "bodyweight")
    sets = client.post(f"{API}/strength/sets", headers=h, json={"exercise_id": pushup["id"], "weight_kg": "5", "reps": 8}).json()
    assert Decimal(sets[0]["load_kg"]) == Decimal("63.00")  # Neha: 58 kg + 5 kg added


# 12. Races ---------------------------------------------------------------------------------

def test_duplicate_reference_race_is_a_409_not_a_500(client, make_gym, monkeypatch):
    from app.services import billing
    g = make_gym()
    h = g["headers"]
    m = _member(client, h, "Race Raj")
    body = {"member_id": m["id"], "amount": "100", "paid_amount": "100", "payment_date": str(today()), "payment_method": "upi", "reference": "UPI-RACE-1"}
    assert client.post(f"{API}/payments", headers=h, json=body).status_code == 201
    monkeypatch.setattr(billing, "check_reference", lambda *a, **k: None)  # as if the other desk's insert landed after our check
    r = client.post(f"{API}/payments", headers=h, json=body)
    assert r.status_code == 409


# 16. Daily job keeps going ----------------------------------------------------------------

def test_one_broken_gym_does_not_stop_the_daily_job(make_gym, monkeypatch):
    from app.jobs import daily
    g = make_gym()
    real = daily.run_for_gym

    def flaky(db, gym):
        if gym.id == g["gym"]["id"]:
            raise RuntimeError("bad data in this gym")
        return real(db, gym)

    monkeypatch.setattr(daily, "run_for_gym", flaky)
    results = daily.run()
    broken = [r for r in results if r["gym_id"] == g["gym"]["id"]]
    assert broken == [{"gym_id": g["gym"]["id"], "error": "RuntimeError"}]
    assert any("expired" in r for r in results)  # the other gyms still ran


# 17. GST invoices and DPDP -------------------------------------------------------------------

def test_gst_invoice_splits_inclusive_price_and_numbers_run_in_series(client, make_gym):
    g = make_gym()
    h = g["headers"]
    assert client.patch(f"{API}/gyms/me", headers=h, json={"gstin": "bad"}).status_code == 422
    assert client.patch(f"{API}/gyms/me", headers=h, json={"gstin": "09ABCDE1234F1Z5"}).status_code == 200
    m = _member(client, h, "Gst Gaurav")
    _membership(client, g, m)
    inv = client.get(f"{API}/invoices?member_id={m['id']}", headers=h).json()[0]
    assert Decimal(inv["amount"]) == Decimal("999")  # price includes GST
    assert Decimal(inv["taxable_amount"]) == Decimal("846.61") and Decimal(inv["tax_amount"]) == Decimal("152.39")
    detail = client.get(f"{API}/invoices/{inv['id']}", headers=h).json()
    assert detail["sac"] == "999723" and detail["gym"]["gstin"] == "09ABCDE1234F1Z5"
    assert Decimal(detail["cgst"]) + Decimal(detail["sgst"]) == Decimal("152.39")
    m2 = _member(client, h, "Gst Gita", "9444400009")
    _membership(client, g, m2)
    numbers = sorted(i["invoice_number"] for i in client.get(f"{API}/invoices", headers=h).json())
    fy = "26-27" if today().month >= 4 else "25-26"
    assert numbers[-2:] == [f"INV/{fy}/00001", f"INV/{fy}/00002"] or numbers == [f"INV/{fy}/00001", f"INV/{fy}/00002"]
    assert all(len(n) <= 16 for n in numbers)

    client.patch(f"{API}/gyms/me", headers=h, json={"prices_include_gst": False})
    m3 = _member(client, h, "Gst Gopal", "9444400010")
    _membership(client, g, m3)
    on_top = client.get(f"{API}/invoices?member_id={m3['id']}", headers=h).json()[0]
    assert Decimal(on_top["amount"]) == Decimal("1178.82") and Decimal(on_top["taxable_amount"]) == Decimal("999.00")


def test_member_export_and_erasure(client, make_gym):
    g = make_gym()
    h = g["headers"]
    m = _member(client, h, "Private Priya", "9444400011")
    _membership(client, g, m)
    login = client.post(f"{API}/members/{m['id']}/login", headers=h, json={"email": "priya-private@example.com", "password": "priya-pass-1"})
    assert login.status_code == 201
    mh = {"Authorization": "Bearer " + client.post(f"{API}/auth/login", json={"email": "priya-private@example.com", "password": "priya-pass-1"}).json()["access_token"]}
    mine = client.get(f"{API}/me/export", headers=mh)
    assert mine.status_code == 200 and mine.json()["profile"]["name"] == "Private Priya"
    assert client.post(f"{API}/me/erasure-request", headers=mh).status_code == 202
    assert any(n["notification_type"] == "erasure_request" for n in client.get(f"{API}/notifications", headers=h).json())

    exported = client.get(f"{API}/members/{m['id']}/export", headers=h)
    assert "attachment" in exported.headers["content-disposition"] and exported.json()["login_email"] == "priya-private@example.com"

    erased = client.post(f"{API}/members/{m['id']}/erase", headers=h).json()
    assert erased["name"] == "Erased member" and erased["mobile_number"] == "erased" and erased["email"] is None and erased["erased_at"]
    assert client.get(f"{API}/auth/me", headers=mh).status_code == 401
    assert client.post(f"{API}/auth/login", json={"email": "priya-private@example.com", "password": "priya-pass-1"}).status_code == 401
    invoices = client.get(f"{API}/invoices?member_id={m['id']}", headers=h).json()
    assert len(invoices) == 1 and invoices[0]["member_name"] == "Erased member"  # accounts stay, name gone
    log = " ".join(a["detail"] or "" for a in client.get(f"{API}/audit?limit=100", headers=h).json())
    assert "Private Priya" not in log


def _paid_member(client, g, name: str, mobile: str, email: str) -> dict:
    """A member with a membership, a payment for it and a login that asked to be erased."""
    h = g["headers"]
    m = _member(client, h, name, mobile)
    ms = _membership(client, g, m)
    pay = client.post(f"{API}/payments", headers=h, json={"member_id": m["id"], "membership_id": ms["id"], "amount": "999", "paid_amount": "999",
                                                          "payment_date": str(today()), "payment_method": "cash"})
    assert pay.status_code == 201, pay.text
    assert client.post(f"{API}/members/{m['id']}/login", headers=h, json={"email": email, "password": "erase-pass-1"}).status_code == 201
    mh = {"Authorization": "Bearer " + client.post(f"{API}/auth/login", json={"email": email, "password": "erase-pass-1"}).json()["access_token"]}
    assert client.post(f"{API}/me/erasure-request", headers=mh).status_code == 202
    return {**m, "membership": ms, "payment": pay.json()}


def _gym_lines(gym_id: str) -> dict[str, tuple[str, str | None, str | None]]:
    with SessionLocal() as db:
        return {a.id: (a.entity_type, a.entity_id, a.detail) for a in db.scalars(select(models.AuditLog).where(models.AuditLog.gym_id == gym_id))}


def _erasure_notices(gym_id: str) -> list[tuple[str | None, str]]:
    with SessionLocal() as db:
        stmt = select(models.Notification).where(models.Notification.gym_id == gym_id, models.Notification.notification_type == "erasure_request")
        return sorted((n.dedupe_key, n.message) for n in db.scalars(stmt))


def test_erasing_ra_leaves_ramesh_kumar_unchanged(client, make_gym):
    g = make_gym()
    h, gym_id = g["headers"], g["gym"]["id"]
    ra = _paid_member(client, g, "Ra", "9444400031", "erase-ra@example.com")
    ramesh = _paid_member(client, g, "Ramesh Kumar", "9444400032", "erase-ramesh@example.com")
    with SessionLocal() as db:  # notices written before they had a key
        db.execute(update(models.Notification).where(models.Notification.gym_id == gym_id).values(dedupe_key=None))
        db.commit()
    before, notices = _gym_lines(gym_id), _erasure_notices(gym_id)
    assert any("Ramesh Kumar" in (d or "") for _, _, d in before.values())

    assert client.post(f"{API}/members/{ra['id']}/erase", headers=h).status_code == 200
    after = _gym_lines(gym_id)
    hers = {ra["id"], ra["membership"]["id"], ra["payment"]["id"]}
    assert [after[i] for i, line in before.items() if line[1] not in hers] == [line for line in before.values() if line[1] not in hers]
    assert [after[i][2] for i, line in before.items() if line[1] in hers] == [None] * sum(line[1] in hers for line in before.values())
    assert _erasure_notices(gym_id) == [n for n in notices if n[1].startswith("Ramesh Kumar ")]
    assert client.get(f"{API}/members/{ramesh['id']}", headers=h).json()["name"] == "Ramesh Kumar"


def test_erasing_a_renamed_member_leaves_no_name_reason_or_notice(client, make_gym):
    g = make_gym()
    h, gym_id = g["headers"], g["gym"]["id"]
    m = _paid_member(client, g, "Sunita Rao", "9444400033", "erase-sunita@example.com")
    assert _erasure_notices(gym_id) == [(f"erasure:{m['id']}", "Sunita Rao asked for their data to be deleted. Open Members, find them and choose Erase data.")]
    assert client.patch(f"{API}/members/{m['id']}", headers=h, json={"name": "Sunita Verma"}).status_code == 200
    voided = client.post(f"{API}/payments/{m['payment']['id']}/void", headers=h, json={"reason": "Paid twice by mistake", "refunded": True})
    assert voided.status_code == 200, voided.text
    cancelled = client.post(f"{API}/memberships/{m['membership']['id']}/cancel", headers=h, json={"reason": "Knee surgery, back in March"})
    assert cancelled.status_code == 200, cancelled.text

    assert client.post(f"{API}/members/{m['id']}/erase", headers=h).status_code == 200
    with SessionLocal() as db:
        ms = db.get(models.Membership, m["membership"]["id"])
        pay = db.get(models.Payment, m["payment"]["id"])
        assert ms.cancel_reason is None and ms.status == "cancelled"
        assert pay.void_reason is None and pay.status == "void" and pay.refunded
    texts = [d or "" for _, _, d in _gym_lines(gym_id).values()] + [n["message"] for n in client.get(f"{API}/notifications", headers=h).json()]
    for word in ("Sunita", "Rao", "Verma", "Knee surgery", "Paid twice"):
        assert not [t for t in texts if word in t], word
    assert not any(n["notification_type"] == "erasure_request" for n in client.get(f"{API}/notifications", headers=h).json())
