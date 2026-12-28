"""Selling and renewing memberships: two desks at once, price changes, discounts."""

import threading

import pytest
from sqlalchemy import select

from app import models
from app.core.database import SessionLocal, engine

API = "/api/v1"


def add_member(client, headers, name="Kiran", mobile="9876511122"):
    r = client.post(f"{API}/members", headers=headers, json={"name": name, "mobile_number": mobile, "join_date": "2026-12-01"})
    assert r.status_code == 201, r.text
    return r.json()


@pytest.mark.skipif(engine.dialect.name != "postgresql", reason="SQLite has no row locks")
def test_two_desks_renewing_the_same_member_at_once_do_not_overlap(client, make_gym):
    """Both desks used to read "ends today" and both start the renewal on the same day."""
    gym = make_gym()
    member = add_member(client, gym["headers"])
    barrier, codes = threading.Barrier(4), []

    def renew():
        barrier.wait()
        r = client.post(f"{API}/memberships", headers=gym["headers"], json={"member_id": member["id"], "plan_id": gym["plans"]["Monthly"]["id"]})
        codes.append(r.status_code)

    threads = [threading.Thread(target=renew) for _ in range(4)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert codes == [201] * 4
    with SessionLocal() as db:
        rows = list(db.scalars(select(models.Membership).where(models.Membership.member_id == member["id"]).order_by(models.Membership.start_date)))
    for earlier, later in zip(rows, rows[1:], strict=False):
        assert earlier.expiry_date < later.start_date


def test_owner_changes_a_plan_and_old_sales_keep_their_price(client, make_gym):
    gym = make_gym()
    h, plan = gym["headers"], gym["plans"]["Monthly"]
    member = add_member(client, h)
    client.post(f"{API}/memberships", headers=h, json={"member_id": member["id"], "plan_id": plan["id"]})
    r = client.patch(f"{API}/membership-plans/{plan['id']}", headers=h, json={"price": "1199", "name": "Monthly gym"})
    assert r.status_code == 200, r.text
    assert (r.json()["price"], r.json()["name"]) == ("1199.00", "Monthly gym")
    client.post(f"{API}/memberships", headers=h, json={"member_id": member["id"], "plan_id": plan["id"]})
    amounts = [i["amount"] for i in client.get(f"{API}/invoices?member_id={member['id']}", headers=h).json()]
    assert sorted(amounts) == ["1199.00", "999.00"]


def test_a_plan_switched_off_cannot_be_sold(client, make_gym):
    gym = make_gym()
    h, plan = gym["headers"], gym["plans"]["Annual"]
    member = add_member(client, h)
    assert client.patch(f"{API}/membership-plans/{plan['id']}", headers=h, json={"is_active": False}).status_code == 200
    r = client.post(f"{API}/memberships", headers=h, json={"member_id": member["id"], "plan_id": plan["id"]})
    assert r.status_code == 409


def test_plan_names_are_free_text_but_not_twice(client, make_gym):
    gym = make_gym()
    h = gym["headers"]
    student = {"name": "Student Monthly", "duration_months": 1, "price": "699"}
    assert client.post(f"{API}/membership-plans", headers=h, json=student).status_code == 201
    assert client.post(f"{API}/membership-plans", headers=h, json={**student, "name": "student monthly "}).status_code == 409
    assert client.patch(f"{API}/membership-plans/{gym['plans']['Annual']['id']}", headers=h, json={"name": "Student Monthly"}).status_code == 409
    assert client.patch(f"{API}/membership-plans/{gym['plans']['Annual']['id']}", headers=h, json={"price": None}).status_code == 422


def test_only_the_owner_edits_plans_and_only_their_own(client, auth, gym_b):
    plan = client.get(f"{API}/membership-plans", headers=auth()).json()[0]
    assert client.patch(f"{API}/membership-plans/{plan['id']}", headers=auth("reception@gymflow.example.com"), json={"price": "1"}).status_code == 403
    assert client.patch(f"{API}/membership-plans/{plan['id']}", headers=gym_b["headers"], json={"price": "1"}).status_code == 404


def test_discount_lowers_the_invoice_and_is_the_owners_to_give(client, make_gym, auth):
    gym = make_gym()
    h, plan = gym["headers"], gym["plans"]["Quarterly"]
    member = add_member(client, h)
    body = {"member_id": member["id"], "plan_id": plan["id"]}
    assert client.post(f"{API}/memberships", headers=h, json={**body, "discount": "2699.01"}).status_code == 422
    assert client.post(f"{API}/memberships", headers=h, json={**body, "discount": "200"}).status_code == 201
    invoice = client.get(f"{API}/invoices?member_id={member['id']}", headers=h).json()[0]
    assert invoice["amount"] == "2499.00" and "Rs 200.00 off" in invoice["description"]
    client.post(f"{API}/users", headers=h, json={"name": "Desk", "email": "desk-discount@example.com", "password": "password123", "role": "receptionist"})
    desk = auth("desk-discount@example.com")
    assert client.post(f"{API}/memberships", headers=desk, json={**body, "discount": "10"}).status_code == 403
    assert client.post(f"{API}/memberships", headers=desk, json=body).status_code == 201
