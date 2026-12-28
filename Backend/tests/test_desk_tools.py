"""Check-in by name, members brought over from Excel, today's list and the money page."""

from datetime import timedelta

import pytest
from sqlalchemy import event, select

from app import models
from app.core.database import SessionLocal, engine
from app.core.timeutils import gym_today, utcnow

API = "/api/v1"
TODAY = gym_today("Asia/Kolkata")


@pytest.fixture
def gym(make_gym):
    return make_gym()


def add(client, gym, name, mobile, **more):
    r = client.post(f"{API}/members", headers=gym["headers"], json={"name": name, "mobile_number": mobile, "join_date": "2026-01-01", **more})
    assert r.status_code == 201, r.text
    return r.json()


def bring(client, gym, text, **more):
    return client.post(f"{API}/members/import", headers=gym["headers"], json={"text": text, **more})


def dmy(day):
    return day.strftime("%d/%m/%Y")


def test_check_in_by_name(client, gym, gym_b):
    m = add(client, gym, "No Phone", "9800000001")
    r = client.post(f"{API}/attendance/check-in", headers=gym["headers"], json={"member_id": m["id"]})
    assert r.status_code == 201 and (r.json()["source_type"], r.json()["member_name"]) == ("manual", "No Phone")
    assert client.post(f"{API}/attendance/check-in", headers=gym["headers"], json={"qr_token": m["qr_token"]}).json()["id"] == r.json()["id"]
    assert client.post(f"{API}/attendance/check-in", headers=gym_b["headers"], json={"member_id": m["id"]}).status_code == 404
    assert client.post(f"{API}/attendance/check-in", headers=gym["headers"], json={}).status_code == 422


def test_import_checks_first_then_saves_the_good_rows(client, gym):
    add(client, gym, "Already Here", "+91 98000 00009")
    end, gone = TODAY + timedelta(days=20), TODAY - timedelta(days=5)
    sheet = "\n".join([
        "Full Name\tMobile No.\tE-mail\tPackage\tValid Till\tBalance\tLocker",
        f"Ravi  Kumar\t+91 98000 00001\travi@example.com\tmonthly\t{dmy(end)}\tRs. 1,500/-\t7",
        f"Seema\t9800000002.0\t\tAnnual\t{dmy(gone)}\t\t",
        "Only Name\t9800000003\t\t\t\t\t",
        "Already Here\t98000 00009\t\t\t\t\t",
        "Twice In Sheet\t9800000001\t\t\t\t\t",
        "Short\t98\t\t\t\t\t",
        "Excel Ate It\t9.8E+09\t\t\t\t\t",
        f"Odd Plan\t9800000004\t\tGold\t{dmy(end)}\t\t",
        "Odd Date\t9800000005\t\tMonthly\t31/02/2027\t\t",
        "",
    ])
    r = bring(client, gym, sheet)
    assert r.status_code == 200, r.text
    b = r.json()
    assert (b["ok"], b["duplicates"], b["errors"], b["saved"], b["ignored_columns"]) == (3, 2, 4, False, ["Locker"])
    assert [x["status"] for x in b["rows"]] == ["ok", "ok", "ok", "duplicate", "duplicate", "error", "error", "error", "error"]
    assert len(client.get(f"{API}/members", headers=gym["headers"]).json()) == 1  # only checked
    assert bring(client, gym, sheet, dry_run=False).json()["saved"] is True
    members = {m["name"]: m for m in client.get(f"{API}/members", headers=gym["headers"]).json()}
    assert set(members) == {"Already Here", "Ravi Kumar", "Seema", "Only Name"}
    ravi = members["Ravi Kumar"]
    assert (ravi["mobile_number"], ravi["email"], ravi["whatsapp_consent"]) == ("9800000001", "ravi@example.com", False)
    rows = client.get(f"{API}/memberships", headers=gym["headers"], params={"member_id": ravi["id"]}).json()
    assert [(x["plan_name"], x["expiry_date"], x["status"]) for x in rows] == [("Monthly", end.isoformat(), "active")]
    assert client.get(f"{API}/memberships", headers=gym["headers"], params={"member_id": members["Seema"]["id"]}).json()[0]["status"] == "expired"
    bills = client.get(f"{API}/invoices", headers=gym["headers"], params={"member_id": ravi["id"]}).json()
    assert [(x["amount"], x["due_amount"]) for x in bills] == [("1500.00", "1500.00")]
    again = bring(client, gym, sheet, dry_run=False).json()
    assert (again["ok"], again["saved"]) == (0, False)  # the same sheet twice adds nobody


def test_an_old_balance_gets_no_new_gst(client, gym):
    client.patch(f"{API}/gyms/me", headers=gym["headers"], json={"gstin": "09ABCDE1234F1Z5", "prices_include_gst": False})
    bring(client, gym, "name,phone,due\nOld,9800000011,500", dry_run=False)
    bill = client.get(f"{API}/invoices", headers=gym["headers"]).json()[0]
    assert (bill["amount"], bill["tax_amount"]) == ("500.00", None)


def test_import_default_plan_consent_and_refusals(client, gym, gym_b, auth, make_gym):
    end = dmy(TODAY + timedelta(days=9))
    text = f"name;mobile;expiry\nA One;9800000021;{end}"
    assert bring(client, gym, text).json()["errors"] == 1
    r = bring(client, gym, text, default_plan_id=gym["plans"]["Quarterly"]["id"], whatsapp_consent=True, dry_run=False)
    assert r.json()["saved"] is True
    assert client.get(f"{API}/members", headers=gym["headers"]).json()[0]["whatsapp_consent"] is True
    assert bring(client, gym, text, default_plan_id=client.get(f"{API}/membership-plans", headers=gym_b["headers"]).json()[0]["id"]).status_code == 404
    assert bring(client, gym, "9800000031,Someone").status_code == 422
    assert bring(client, gym, "name,mobile\n" + "\n".join(f"P{i},98{i:08d}" for i in range(1001))).status_code == 422
    assert client.post(f"{API}/members/import", headers=auth("reception@gymflow.example.com"), json={"text": text}).status_code == 403
    small = make_gym("free")
    assert bring(client, small, "name,mobile\n" + "\n".join(f"P{i},98{i:08d}" for i in range(51))).status_code == 402


def test_todays_list_has_each_person_once_with_every_reason(client, gym, auth):
    h = gym["headers"]
    sheet = "\n".join([
        "name,mobile,plan,expiry,due",
        f"Ended,9800000101,Monthly,{dmy(TODAY - timedelta(days=2))},",
        f"Ending,9800000102,Monthly,{dmy(TODAY + timedelta(days=1))},700",
        f"Fine,9800000103,Monthly,{dmy(TODAY + timedelta(days=20))},",
        f"Long gone,9800000104,Monthly,{dmy(TODAY - timedelta(days=60))},",
        f"Renewed,9800000105,Monthly,{dmy(TODAY + timedelta(days=1))},",
        "Owes,9800000106,,,300",
    ])
    assert bring(client, gym, sheet, dry_run=False, whatsapp_consent=True).json()["ok"] == 6
    ids = {m["name"]: m["id"] for m in client.get(f"{API}/members", headers=h).json()}
    client.post(f"{API}/memberships", headers=h, json={"member_id": ids["Renewed"], "plan_id": gym["plans"]["Monthly"]["id"]})
    with SessionLocal() as db:
        for inv in db.scalars(select(models.Invoice).where(models.Invoice.gym_id == gym["gym"]["id"], models.Invoice.membership_id.is_(None))):
            inv.issued_on = TODAY - timedelta(days=5)
        db.commit()
    board = client.get(f"{API}/dashboard/today", headers=h).json()
    assert [(p["name"], [r["kind"] for r in p["reasons"]]) for p in board["people"]] == [("Ended", ["ended"]), ("Ending", ["ending", "due"]), ("Owes", ["due"])]
    assert board["people"][1]["reasons"][1]["amount"] == "700.00"
    assert all(p["whatsapp_link"].startswith("https://wa.me/9198") for p in board["people"])
    assert (board["people_total"], board["join_requests"], board["payment_claims"], board["on_duty"]) == (3, 0, 0, [])
    assert client.get(f"{API}/dashboard/today", headers=auth("trainer@gymflow.example.com")).status_code == 403


def test_money_by_month_method_and_plan(client, gym, auth):
    h = gym["headers"]
    m = add(client, gym, "Payer", "9800000201", )
    client.post(f"{API}/memberships", headers=h, json={"member_id": m["id"], "plan_id": gym["plans"]["Monthly"]["id"]})
    last_month = TODAY.replace(day=1) - timedelta(days=1)

    def pay(amount, method, day):
        return client.post(f"{API}/payments", headers=h, json={"member_id": m["id"], "amount": amount, "paid_amount": amount, "payment_date": day.isoformat(), "payment_method": method}).json()

    pay("100.50", "cash", TODAY)
    pay("200", "upi", TODAY)
    pay("50", "cash", last_month)
    wrong = pay("999", "cash", TODAY)
    client.post(f"{API}/payments/{wrong['id']}/void", headers=h, json={"reason": "mistake"})
    r = client.get(f"{API}/reports/money", headers=h, params={"months": 3}).json()
    assert [x["total"] for x in r["months"]] == ["0.00", "50.00", "300.50"]
    assert r["months"][2]["by_method"] == {"cash": "100.50", "upi": "200.00"}
    monthly = next(p for p in r["plans"] if p["name"] == "Monthly")
    assert (monthly["active_members"], monthly["sold_90_days"]) == (1, 1)
    assert client.get(f"{API}/reports/money", headers=auth("reception@gymflow.example.com")).status_code == 403


def test_trainers_do_not_see_the_gyms_money(client, auth):
    trainer = client.get(f"{API}/dashboard/summary", headers=auth("trainer@gymflow.example.com")).json()
    assert trainer["total_members"] >= 1
    assert (trainer["revenue"], trainer["revenue_this_month"], trainer["dues_outstanding"]) == (None, None, None)
    assert client.get(f"{API}/dashboard/summary", headers=auth("reception@gymflow.example.com")).json()["revenue"] is not None
    assert client.get(f"{API}/reports/business-overview", headers=auth("trainer@gymflow.example.com")).status_code == 403


def test_plans_that_ran_out_do_not_hide_the_running_ones(client, gym):
    """The list was ordered by end date from the oldest, 200 rows at most: after a year or two
    a gym saw only memberships that ended long ago."""
    m = add(client, gym, "Old Timer", "9000011111")
    plan = client.get(f"{API}/membership-plans", headers=gym["headers"]).json()[0]
    sold = client.post(f"{API}/memberships", headers=gym["headers"], json={"member_id": m["id"], "plan_id": plan["id"]}).json()
    with SessionLocal() as db:
        for i in range(3):
            days = {"start_date": TODAY - timedelta(days=800 - i), "expiry_date": TODAY - timedelta(days=700 - i)}
            db.add(models.Membership(gym_id=m["gym_id"], member_id=m["id"], plan_id=plan["id"], status="expired", **days))
        db.commit()
    running = client.get(f"{API}/memberships?ended=false", headers=gym["headers"]).json()
    assert [r["id"] for r in running] == [sold["id"]]
    over = client.get(f"{API}/memberships?ended=true", headers=gym["headers"]).json()
    assert [r["days_left"] for r in over] == [-698, -699, -700]
    assert client.get(f"{API}/memberships?cancelled=true", headers=gym["headers"]).json() == []
    client.post(f"{API}/memberships/{sold['id']}/cancel", headers=gym["headers"], json={"reason": "moved city"})
    assert [r["id"] for r in client.get(f"{API}/memberships?cancelled=true", headers=gym["headers"]).json()] == [sold["id"]]


def test_payments_list_has_names_and_upi_link_has_a_qr(client, auth):
    owner = auth("owner@gymflow.example.com")
    rows = client.get(f"{API}/payments", headers=owner).json()
    assert rows and all(r["member_name"] for r in rows)
    link = client.get(f"{API}/payments/upi-link?member_id={rows[0]['member_id']}&amount=500", headers=owner).json()
    assert link["qr_svg"].lstrip().startswith(("<?xml", "<svg")) and "am=500" in link["upi_uri"]


@pytest.mark.parametrize("due", ["nan", "NaN", "Infinity", "1e30", "-5"])
def test_import_names_a_due_that_is_not_an_amount(client, gym, due):
    r = bring(client, gym, f"Name,Mobile,Due\nRavi,9876543210,{due}")
    assert r.status_code == 200, r.text
    assert r.json()["errors"] == 1 and "due" in r.json()["rows"][0]["message"]


def test_lists_do_not_ask_the_database_once_per_person(client, gym):
    """A big gym must not be slower than a small one by a query for each row."""
    h = gym["headers"]
    pages = ("/dashboard/today", "/notifications", "/invoices", "/payments", "/memberships")
    asked = []

    def count(*_):
        asked.append(1)

    def queries(path):
        asked.clear()
        assert client.get(f"{API}{path}", headers=h).status_code == 200
        return len(asked)

    def grow(start, n):
        rows = "\n".join(f"P{i},98000{i:05d},Monthly,{dmy(TODAY + timedelta(days=20))},100" for i in range(start, start + n))
        assert bring(client, gym, "name,mobile,plan,expiry,due\n" + rows, dry_run=False).json()["ok"] == n
        with SessionLocal() as db:  # everybody came once, then stopped, and owes for long
            for m in db.scalars(select(models.Member).where(models.Member.gym_id == gym["gym"]["id"], models.Member.name.in_([f"P{i}" for i in range(start, start + n)]))):
                at = utcnow() - timedelta(days=20)
                db.add(models.AttendanceRecord(gym_id=m.gym_id, member_id=m.id, check_in_time=at, check_out_time=at, source_type="qr_code"))
                db.add(models.Notification(gym_id=m.gym_id, member_id=m.id, channel="in_app", notification_type="x", title="x", message="x", status="pending"))
            db.commit()

    event.listen(engine, "before_cursor_execute", count)
    try:
        grow(0, 2)
        few = [queries(p) for p in pages]
        grow(2, 10)
        assert client.get(f"{API}/dashboard/today", headers=h).json()["people_total"] == 12
        assert [queries(p) for p in pages] == few
    finally:
        event.remove(engine, "before_cursor_execute", count)


def test_a_gym_can_leave_with_its_list_and_come_back(client, gym, make_gym):
    ends = TODAY + timedelta(days=9)
    bring(client, gym, f"name,mobile,address,plan,expiry,due\nसीमा देवी,9800000201,Civil Lines,Monthly,{dmy(ends)},250\n=1+1,9800000202,,,,", dry_run=False)
    r = client.get(f"{API}/reports/members.csv", headers=gym["headers"])
    assert r.content.startswith(b"\xef\xbb\xbf")  # without it Excel garbles Hindi
    text = r.content.decode("utf-8")
    assert "सीमा देवी,9800000201,,Civil Lines," in text
    assert f",Monthly,{ends.isoformat()},250.00" in text and "'=1+1" in text
    other = make_gym()
    back = bring(client, other, text, dry_run=False).json()
    assert (back["ok"], back["errors"]) == (2, 0)
    assert client.get(f"{API}/reports/members.csv", headers=other["headers"]).content.decode("utf-8").count(f"Monthly,{ends.isoformat()},250.00") == 1


def test_payments_file_for_the_accountant(client, gym, gym_b, auth):
    h = gym["headers"]
    ravi = add(client, gym, "Ravi", "9800000301")
    pay = {"member_id": ravi["id"], "paid_amount": "500", "amount": "500", "payment_method": "upi", "reference": "712300000001", "payment_date": TODAY.isoformat()}
    first = client.post(f"{API}/payments", headers=h, json=pay)
    assert first.status_code == 201, first.text
    client.post(f"{API}/payments", headers=h, json={**pay, "payment_method": "cash", "reference": None, "payment_date": (TODAY - timedelta(days=100)).isoformat()})
    client.post(f"{API}/payments/{first.json()['id']}/void", headers=h, json={"reason": "typed twice"})
    lines = client.get(f"{API}/reports/payments.csv?months=1", headers=h).content.decode("utf-8-sig").splitlines()
    assert len(lines) == 2 and f"{TODAY.isoformat()},Ravi,9800000301,500.00,upi,712300000001,,void" in lines[1]
    assert len(client.get(f"{API}/reports/payments.csv?months=12", headers=h).text.splitlines()) == 3
    assert "Ravi" not in client.get(f"{API}/reports/payments.csv?months=12", headers=gym_b["headers"]).text
    assert client.get(f"{API}/reports/payments.csv", headers=auth("reception@gymflow.example.com")).status_code == 403


def test_the_days_money_matches_the_cash_box(client, gym, gym_b, auth):
    h = gym["headers"]
    ravi = add(client, gym, "Ravi", "9800000401")

    def pay(amount, method, day=TODAY):
        r = client.post(f"{API}/payments", headers=h, json={
            "member_id": ravi["id"], "amount": amount, "paid_amount": amount, "payment_method": method, "payment_date": day.isoformat()})
        assert r.status_code == 201, r.text
        return r.json()["id"]

    pay("100.50", "cash")
    pay("200", "cash")
    pay("300", "upi")
    wrong = pay("999", "cash")
    client.post(f"{API}/payments/{wrong}/void", headers=h, json={"reason": "typed twice"})
    pay("50", "card", TODAY - timedelta(days=1))
    day = client.get(f"{API}/payments/day", headers=h).json()
    assert (day["day"], day["total"], day["by_method"], day["payments"], day["voided"]) == (TODAY.isoformat(), "600.50", {"cash": "300.50", "upi": "300.00"}, 3, 1)
    before = client.get(f"{API}/payments/day?day={TODAY - timedelta(days=1)}", headers=h).json()
    assert (before["total"], before["payments"]) == ("50.00", 1)
    assert client.get(f"{API}/payments/day", headers=gym_b["headers"]).json()["payments"] == 0
    assert client.get(f"{API}/payments/day", headers=auth("trainer@gymflow.example.com")).status_code == 403


def test_a_mobile_number_is_found_however_it_was_typed(client, gym):
    add(client, gym, "Spaced", "+91 98765-43210")
    add(client, gym, "Plain", "9876500000")

    def names(q):
        return [m["name"] for m in client.get(f"{API}/members", headers=gym["headers"], params={"q": q}).json()]

    for q in ("9876543210", "98765 43210", "+919876543210", "09876543210", "43210"):
        assert names(q) == ["Spaced"], q
    assert names("98765") == ["Plain", "Spaced"]
    assert names("+91 98765 00000") == ["Plain"]
    assert names("lane 5") == []  # digits inside words are not a phone number


def test_a_voided_payment_frees_its_upi_reference(client, gym):
    """Saved on the wrong person: undo it, then save the same bank reference on the right one."""
    h = gym["headers"]
    ravi, sita = add(client, gym, "Ravi", "9800000501"), add(client, gym, "Sita", "9800000502")

    def pay(member, reference):
        return client.post(f"{API}/payments", headers=h, json={
            "member_id": member["id"], "amount": "500", "paid_amount": "500", "payment_method": "upi", "reference": reference, "payment_date": TODAY.isoformat()})

    wrong = pay(ravi, "712300000501")
    assert pay(sita, "7123 0000 0501").status_code == 409  # the same number typed with spaces
    client.post(f"{API}/payments/{wrong.json()['id']}/void", headers=h, json={"reason": "wrong person"})
    right = pay(sita, " 7123 0000 0501 ")
    assert right.status_code == 201 and right.json()["reference"] == "712300000501", right.text
    assert pay(ravi, "712300000501").status_code == 409
    assert [pay(ravi, "  ").json()["reference"] for _ in range(2)] == [None, None]  # blank is no reference


def test_people_the_old_list_archived_do_not_come_back(client, gym):
    r = bring(client, gym, "name,mobile,status\nOld,9800000601,archived\nNow,9800000602,active", dry_run=False).json()
    assert (r["ok"], r["errors"]) == (1, 1) and "archived" in r["rows"][0]["message"]


def test_a_value_too_long_is_refused_not_a_crash(client, gym):
    body = {"name": "Long", "mobile_number": "9800000701", "join_date": TODAY.isoformat()}
    assert client.post(f"{API}/members", headers=gym["headers"], json={**body, "emergency_contact": "x" * 81}).status_code == 422
    long_mail = "a" * 60 + "@" + ".".join(["b" * 60] * 3) + ".com"  # a valid address longer than the column
    r = client.post(f"{API}/members", headers=gym["headers"], json={**body, "email": long_mail})
    assert r.status_code == (422 if engine.dialect.name == "postgresql" else 201), r.text


def test_the_activity_log_names_the_member_and_only_what_changed(client, gym):
    body = {"name": "Kavita Rao", "mobile_number": "9800000702", "address": "Old road", "join_date": TODAY.isoformat()}
    made = client.post(f"{API}/members", headers=gym["headers"], json=body).json()
    client.put(f"{API}/members/{made['id']}", headers=gym["headers"], json={**body, "address": "New road", "mobile_number": "9800000703"})
    entry = next(e for e in client.get(f"{API}/audit", headers=gym["headers"]).json() if e["action"] == "member.update")
    assert entry["detail"] == "Kavita Rao: address, mobile number"
