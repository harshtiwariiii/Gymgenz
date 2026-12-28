"""Members pay by UPI from the app and type the reference; the desk confirms it."""

import itertools
import threading

import pytest

from app.core.database import engine
from app.core.timeutils import gym_today

API = "/api/v1"
numbers = itertools.count(700000000001)


@pytest.fixture
def shop(client, make_gym, auth):
    """A gym that takes UPI, with one member who has a login."""
    gym = make_gym(upi_id="freshgym@upi")
    h = gym["headers"]
    member = client.post(f"{API}/members", headers=h, json={"name": "Pooja", "mobile_number": "9811100000", "join_date": "2026-12-01"}).json()
    email = f"pooja-{member['id'][:8]}@example.com"
    assert client.post(f"{API}/members/{member['id']}/login", headers=h, json={"email": email, "password": "password123"}).status_code == 201
    return {**gym, "member": member, "me": auth(email)}


def sell(client, shop, plan="Monthly", member=None):
    r = client.post(f"{API}/memberships", headers=shop["headers"], json={"member_id": (member or shop["member"])["id"], "plan_id": shop["plans"][plan]["id"]})
    assert r.status_code == 201, r.text
    return r.json()


def bill(client, shop):
    return client.get(f"{API}/me/billing", headers=shop["me"]).json()


def send(client, shop, **data):
    return client.post(f"{API}/me/payment-claims", headers=shop["me"], json={"reference": str(next(numbers)), **data})


def answer(client, shop, claim, action="confirm", **data):
    return client.post(f"{API}/payment-claims/{claim['id']}/{action}", headers=shop["headers"], json=data)


def test_paying_a_bill_in_two_parts(client, shop):
    sell(client, shop)
    b = bill(client, shop)
    assert b["can_pay"] is True and b["due"] == "999.00" and len(b["plans"]) == 4
    invoice = b["invoices"][0]["id"]
    link = client.post(f"{API}/me/pay-link", headers=shop["me"], json={"invoice_id": invoice, "amount": "400"}).json()
    assert link["upi_uri"].startswith("upi://pay?pa=freshgym%40upi") and "am=400.00" in link["upi_uri"] and link["qr_svg"].startswith("<svg")
    claim = send(client, shop, invoice_id=invoice, amount="400")
    assert claim.status_code == 201, claim.text
    assert bill(client, shop)["due"] == "999.00"  # counts for nothing until the desk checks
    waiting = client.get(f"{API}/payment-claims", headers=shop["headers"]).json()
    assert [(c["member_name"], c["amount"]) for c in waiting] == [("Pooja", "400.00")]
    done = answer(client, shop, claim.json())
    assert done.status_code == 200, done.text
    assert (done.json()["payment"]["payment_method"], done.json()["payment"]["reference"]) == ("upi", claim.json()["reference"])
    assert bill(client, shop)["due"] == "599.00"
    assert answer(client, shop, claim.json()).status_code == 409  # once only
    assert send(client, shop, invoice_id=invoice, amount="600").status_code == 422
    assert answer(client, shop, send(client, shop, invoice_id=invoice).json()).status_code == 200
    assert bill(client, shop)["invoices"] == []
    assert send(client, shop, invoice_id=invoice).status_code == 409


def test_renewing_from_the_app_starts_after_the_current_plan(client, shop):
    first = sell(client, shop)
    b = bill(client, shop)
    plan = next(p for p in b["plans"] if p["name"] == "Quarterly")
    assert plan["starts_on"] > first["expiry_date"]
    claim = send(client, shop, plan_id=plan["id"]).json()
    assert (claim["amount"], claim["what"]) == ("2699.00", "Quarterly plan")
    # The owner raises the price and switches the plan off: the member already paid the old one.
    client.patch(f"{API}/membership-plans/{plan['id']}", headers=shop["headers"], json={"price": "2999", "is_active": False})
    done = answer(client, shop, claim)
    assert done.status_code == 200, done.text
    rows = client.get(f"{API}/memberships", headers=shop["headers"], params={"member_id": shop["member"]["id"]}).json()
    assert [r["plan_name"] for r in rows] == ["Monthly", "Quarterly"] and rows[1]["start_date"] == plan["starts_on"]
    invoices = client.get(f"{API}/invoices", headers=shop["headers"], params={"member_id": shop["member"]["id"]}).json()
    assert {(i["amount"], i["due_amount"]) for i in invoices} == {("999.00", "999.00"), ("2699.00", "0.00")}


def test_gst_on_top_is_part_of_what_the_member_pays(client, shop):
    client.patch(f"{API}/gyms/me", headers=shop["headers"], json={"gstin": "09ABCDE1234F1Z5", "prices_include_gst": False})
    plan = next(p for p in bill(client, shop)["plans"] if p["name"] == "Monthly")
    assert plan["amount"] == "1178.82"
    claim = send(client, shop, plan_id=plan["id"]).json()
    assert answer(client, shop, claim).status_code == 200
    assert bill(client, shop)["due"] == "0.00"
    # Paid with GST on top, confirmed after the owner took the GSTIN off: refused whole.
    claim = send(client, shop, plan_id=plan["id"]).json()
    client.patch(f"{API}/gyms/me", headers=shop["headers"], json={"gstin": None})
    before = len(client.get(f"{API}/memberships", headers=shop["headers"]).json())
    assert answer(client, shop, claim).status_code == 409
    assert len(client.get(f"{API}/memberships", headers=shop["headers"]).json()) == before


def test_a_reference_works_once(client, shop):
    invoice = (sell(client, shop), bill(client, shop)["invoices"][0]["id"])[1]
    assert send(client, shop, invoice_id=invoice, reference="12345").status_code == 422
    ref = str(next(numbers))
    first = send(client, shop, invoice_id=invoice, amount="100", reference=f"{ref[:4]} {ref[4:8]} {ref[8:]}")
    assert first.json()["reference"] == ref
    assert send(client, shop, invoice_id=invoice, amount="100", reference=ref).status_code == 409
    said_no = answer(client, shop, first.json(), "reject", reason="Not in the bank")
    assert said_no.json()["status"] == "rejected"
    assert bill(client, shop)["claims"][0]["reject_reason"] == "Not in the bank"
    again = send(client, shop, invoice_id=invoice, amount="100", reference=ref)  # it was in the bank after all
    assert again.status_code == 201
    # The desk typed the same payment by hand meanwhile.
    client.post(f"{API}/payments", headers=shop["headers"], json={"member_id": shop["member"]["id"], "invoice_id": invoice, "amount": "100", "paid_amount": "100",
                                                                "payment_date": gym_today("Asia/Kolkata").isoformat(), "payment_method": "upi", "reference": ref})
    assert answer(client, shop, again.json()).status_code == 409
    assert bill(client, shop)["due"] == "899.00"
    assert send(client, shop, invoice_id=invoice, amount="100", reference=ref).status_code == 409


def test_only_five_unchecked_payments(client, shop):
    sell(client, shop)
    invoice = bill(client, shop)["invoices"][0]["id"]
    codes = [send(client, shop, invoice_id=invoice, amount="1").status_code for _ in range(6)]
    assert codes == [201] * 5 + [429]


def test_no_upi_id_means_pay_at_the_desk(client, shop):
    sell(client, shop)
    client.patch(f"{API}/gyms/me", headers=shop["headers"], json={"upi_id": None})
    b = bill(client, shop)
    assert b["can_pay"] is False and b["due"] == "999.00"
    assert send(client, shop, invoice_id=b["invoices"][0]["id"]).status_code == 409


def test_other_people_and_other_gyms(client, shop, gym_b, auth):
    h = shop["headers"]
    friend = client.post(f"{API}/members", headers=h, json={"name": "Friend", "mobile_number": "9811100001", "join_date": "2026-12-01"}).json()
    sell(client, shop, member=friend)
    theirs = client.get(f"{API}/invoices", headers=h, params={"member_id": friend["id"]}).json()[0]["id"]
    for path in ("pay-link", "payment-claims"):
        body = {"invoice_id": theirs, "reference": str(next(numbers))}
        assert client.post(f"{API}/me/{path}", headers=shop["me"], json=body).status_code == 404
    other_plan = client.get(f"{API}/membership-plans", headers=gym_b["headers"]).json()[0]["id"]
    assert send(client, shop, plan_id=other_plan).status_code == 404
    claim = send(client, shop, plan_id=shop["plans"]["Monthly"]["id"]).json()
    assert client.get(f"{API}/payment-claims", headers=gym_b["headers"]).json() == []
    assert client.post(f"{API}/payment-claims/{claim['id']}/confirm", headers=gym_b["headers"]).status_code == 404
    assert client.post(f"{API}/payment-claims/{claim['id']}/reject", headers=gym_b["headers"], json={"reason": "no"}).status_code == 404
    assert client.get(f"{API}/payment-claims", headers=shop["me"]).status_code == 403
    assert client.get(f"{API}/payment-claims", headers=auth("trainer@gymflow.example.com")).status_code == 403


def test_export_and_erasure_cover_sent_payments(client, shop):
    claim = send(client, shop, plan_id=shop["plans"]["Monthly"]["id"]).json()
    data = client.get(f"{API}/members/{shop['member']['id']}/export", headers=shop["headers"]).json()
    assert data["upi_payments_sent"][0]["reference"] == claim["reference"]
    assert client.post(f"{API}/members/{shop['member']['id']}/erase", headers=shop["headers"]).status_code == 200
    assert client.get(f"{API}/payment-claims", headers=shop["headers"]).json() == []


@pytest.mark.skipif(engine.dialect.name != "postgresql", reason="SQLite has no row locks")
def test_two_desks_confirming_at_once_record_one_payment(client, shop):
    claim = send(client, shop, plan_id=shop["plans"]["Monthly"]["id"]).json()
    barrier, codes = threading.Barrier(3), []

    def confirm():
        barrier.wait()
        codes.append(answer(client, shop, claim).status_code)

    threads = [threading.Thread(target=confirm) for _ in range(3)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sorted(codes) == [200, 409, 409]
    assert len(client.get(f"{API}/payments", headers=shop["headers"]).json()) == 1
    assert gym_today("Asia/Kolkata").isoformat() == client.get(f"{API}/payments", headers=shop["headers"]).json()[0]["payment_date"]
