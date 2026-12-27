"""Dues that go down when collected (gap 2), invoices per membership, per-gym references."""

from decimal import Decimal

API = "/api/v1"


def _dues(client, h) -> Decimal:
    return Decimal(client.get(f"{API}/dashboard/summary", headers=h).json()["dues_outstanding"])


def _new_member(client, h, name, mobile):
    return client.post(f"{API}/members", headers=h, json={"name": name, "mobile_number": mobile, "join_date": "2026-12-01"}).json()


def test_settling_a_due_reduces_outstanding_dues(client, auth):
    h = auth()
    m = _new_member(client, h, "Due Deepak", "9222200001")
    before = _dues(client, h)
    first = client.post(f"{API}/payments", headers=h, json={"member_id": m["id"], "amount": "1000", "paid_amount": "400", "payment_date": "2026-12-01", "payment_method": "cash"}).json()
    assert _dues(client, h) == before + Decimal("600")

    part = client.post(f"{API}/payments/{first['id']}/settle", headers=h, json={"paid_amount": "250", "payment_date": "2026-12-05", "payment_method": "upi", "reference": "UPI-SETTLE-1"})
    assert part.status_code == 201 and part.json()["settles_payment_id"] == first["id"]
    assert _dues(client, h) == before + Decimal("350")

    too_much = client.post(f"{API}/payments/{first['id']}/settle", headers=h, json={"paid_amount": "351", "payment_date": "2026-12-06", "payment_method": "cash"})
    assert too_much.status_code == 422
    rest = client.post(f"{API}/payments/{first['id']}/settle", headers=h, json={"paid_amount": "350", "payment_date": "2026-12-06", "payment_method": "cash"})
    assert rest.status_code == 201
    assert _dues(client, h) == before
    assert client.post(f"{API}/payments/{first['id']}/settle", headers=h, json={"paid_amount": "1", "payment_date": "2026-12-06", "payment_method": "cash"}).status_code == 409


def test_membership_issues_an_invoice_and_payments_pay_it_off(client, auth):
    h = auth()
    m = _new_member(client, h, "Invoice Isha", "9222200002")
    plan = next(p for p in client.get(f"{API}/membership-plans", headers=h).json() if p["name"] == "Monthly")
    ms = client.post(f"{API}/memberships", headers=h, json={"member_id": m["id"], "plan_id": plan["id"], "start_date": "2026-12-01"}).json()
    invoice = client.get(f"{API}/invoices?member_id={m['id']}", headers=h).json()[0]
    assert invoice["membership_id"] == ms["id"] and invoice["status"] == "pending"
    assert Decimal(invoice["amount"]) == Decimal(plan["price"]) == Decimal(invoice["due_amount"])

    pay = client.post(f"{API}/payments", headers=h, json={"member_id": m["id"], "membership_id": ms["id"], "amount": plan["price"], "paid_amount": "500", "payment_date": "2026-12-01", "payment_method": "cash"}).json()
    assert pay["invoice_id"] == invoice["id"]
    invoice = client.get(f"{API}/invoices?member_id={m['id']}", headers=h).json()[0]
    assert invoice["status"] == "partial" and Decimal(invoice["due_amount"]) == Decimal(plan["price"]) - 500

    # The rest is owed on the invoice, not on the payment: settling the payment is refused,
    # and a second payment against the invoice clears it.
    assert Decimal(pay["due_amount"]) == 0 and Decimal(pay["amount"]) == 500
    rest = str(Decimal(plan["price"]) - 500)
    assert client.post(f"{API}/payments/{pay['id']}/settle", headers=h, json={"paid_amount": rest, "payment_date": "2026-12-03", "payment_method": "upi"}).status_code == 409
    over = client.post(f"{API}/payments", headers=h, json={"member_id": m["id"], "invoice_id": invoice["id"], "amount": plan["price"], "paid_amount": plan["price"], "payment_date": "2026-12-03", "payment_method": "upi"})
    assert over.status_code == 422  # more than is due on the invoice
    second = client.post(f"{API}/payments", headers=h, json={"member_id": m["id"], "invoice_id": invoice["id"], "amount": rest, "paid_amount": rest, "payment_date": "2026-12-03", "payment_method": "upi"})
    assert second.status_code == 201, second.text
    invoice = client.get(f"{API}/invoices?member_id={m['id']}", headers=h).json()[0]
    assert invoice["status"] == "paid" and Decimal(invoice["due_amount"]) == 0
    assert all(i["member_id"] != m["id"] for i in client.get(f"{API}/invoices?unpaid=true", headers=h).json())


def test_payment_references_are_unique_per_gym_only(client, auth, gym_b):
    h = auth()
    m = _new_member(client, h, "Ref Rekha", "9222200003")
    body = {"member_id": m["id"], "amount": "100", "paid_amount": "100", "payment_date": "2026-12-01", "payment_method": "upi", "reference": "UPI-SAME-REF"}
    assert client.post(f"{API}/payments", headers=h, json=body).status_code == 201
    assert client.post(f"{API}/payments", headers=h, json=body).status_code == 409
    # Another gym can record the same UPI reference and learns nothing about gym A.
    other = {**body, "member_id": gym_b["member"]["id"]}
    assert client.post(f"{API}/payments", headers=gym_b["headers"], json=other).status_code == 201
