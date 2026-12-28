"""A new person fills in the joining form on their phone; the desk approves it."""

import threading
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app import models
from app.core.database import SessionLocal, engine
from app.jobs import daily

API = "/api/v1"
J = f"{API}/join-requests"


@pytest.fixture
def gym(client, make_gym):
    g = make_gym()
    r = client.patch(f"{J}/form", headers=g["headers"], json={"enabled": True})
    assert r.status_code == 200, r.text
    return {**g, "code": r.json()["code"], "url": r.json()["url"]}


def fill(client, gym, **more):
    body = {"name": "Imran Ali", "mobile_number": "+91 98111 22333", "accept_privacy": True, **more}
    return client.post(f"{API}/public/join/{gym['code']}", json=body)


def only(client, gym):
    rows = client.get(J, headers=gym["headers"]).json()
    assert len(rows) == 1, rows
    return rows[0]


def test_from_poster_to_paid_member_with_login(client, gym):
    form = client.get(f"{API}/public/join/{gym['code']}").json()
    assert form["gym_name"] == gym["gym"]["name"] and len(form["plans"]) == 4
    assert gym["url"].endswith(f"/join/{gym['code']}")
    assert client.get(f"{J}/form/qr.svg", headers=gym["headers"]).status_code == 200
    plan = gym["plans"]["Monthly"]
    email = f"imran-{gym['code']}@example.com"
    r = fill(client, gym, email=email, password="my-own-pass", plan_id=plan["id"], weight_goal="gain", whatsapp_consent=True, address="Rajendra Nagar")
    assert r.status_code == 201, r.text
    assert set(r.json()) == {"detail"}
    # No login before the desk says yes.
    assert client.post(f"{API}/auth/login", json={"email": email, "password": "my-own-pass"}).status_code == 401
    row = only(client, gym)
    assert (row["mobile_number"], row["plan_id"], row["email_taken"], row["existing_member_id"]) == ("9811122333", plan["id"], False, None)
    assert "password_hash" not in row
    done = client.post(f"{J}/{row['id']}/approve", headers=gym["headers"], json={"plan_id": plan["id"], "paid_amount": "500", "payment_method": "cash"})
    assert done.status_code == 200, done.text
    body = done.json()
    assert body["login_created"] is True and body["due_amount"] == "499.00"
    assert (body["member"]["name"], body["member"]["whatsapp_consent"], body["member"]["address"]) == ("Imran Ali", True, "Rajendra Nagar")
    token = client.post(f"{API}/auth/login", json={"email": email, "password": "my-own-pass"}).json()["access_token"]
    profile = client.get(f"{API}/me/profile", headers={"Authorization": f"Bearer {token}"}).json()
    assert profile["membership"]["plan_name"] == "Monthly"
    assert client.get(J, headers=gym["headers"]).json() == []
    assert client.post(f"{J}/{row['id']}/approve", headers=gym["headers"], json={}).status_code == 404


def test_only_open_forms_with_sound_answers(client, gym, gym_b):
    assert fill(client, gym, mobile_number="12345").status_code == 422
    assert fill(client, gym, accept_privacy=False).status_code == 422
    assert fill(client, gym, email="half@example.com").status_code == 422
    other_plan = client.get(f"{API}/membership-plans", headers=gym_b["headers"]).json()[0]["id"]
    assert fill(client, gym, plan_id=other_plan).status_code == 422
    assert fill(client, gym, website="http://spam").status_code == 201  # a bot sees a normal answer
    assert client.get(J, headers=gym["headers"]).json() == []
    old = gym["code"]
    new = client.post(f"{J}/form/new-code", headers=gym["headers"]).json()["code"]
    assert new != old and client.get(f"{API}/public/join/{old}").status_code == 404
    client.patch(f"{J}/form", headers=gym["headers"], json={"enabled": False})
    assert client.get(f"{API}/public/join/{new}").status_code == 404
    assert client.post(f"{API}/public/join/{new}", json={"name": "Xy", "mobile_number": "9811122333", "accept_privacy": True}).status_code == 404


def test_desk_is_warned_but_the_public_page_gives_nothing_away(client, gym):
    client.post(f"{API}/members", headers=gym["headers"], json={"name": "Imran A", "mobile_number": "098111-22333", "join_date": "2026-12-01"})
    r = fill(client, gym, email="owner@gymflow.example.com", password="my-own-pass")
    assert r.status_code == 201 and set(r.json()) == {"detail"}
    row = only(client, gym)
    assert row["existing_member_name"] == "Imran A" and row["email_taken"] is True
    done = client.post(f"{J}/{row['id']}/approve", headers=gym["headers"], json={}).json()
    assert done["login_created"] is False and done["member"]["has_login"] is False  # joins, without touching the other login


def test_a_refused_approval_changes_nothing(client, gym):
    h, plan = gym["headers"], gym["plans"]["Monthly"]
    other = client.post(f"{API}/members", headers=h, json={"name": "Paid Already", "mobile_number": "9000011111", "join_date": "2026-12-01"}).json()
    client.post(f"{API}/payments", headers=h, json={"member_id": other["id"], "amount": "10", "paid_amount": "10", "payment_date": "2026-12-20", "payment_method": "upi", "reference": "612345678901"})
    fill(client, gym)
    row = only(client, gym)
    before = len(client.get(f"{API}/members", headers=h).json())
    r = client.post(f"{J}/{row['id']}/approve", headers=h, json={"plan_id": plan["id"], "paid_amount": "999", "payment_method": "upi", "reference": "612345678901"})
    assert r.status_code == 409
    r = client.post(f"{J}/{row['id']}/approve", headers=h, json={"plan_id": plan["id"], "paid_amount": "5000"})
    assert r.status_code == 422
    assert len(client.get(f"{API}/members", headers=h).json()) == before
    assert only(client, gym)["id"] == row["id"]
    assert client.get(f"{API}/memberships", headers=h).json() == []


def test_the_member_limit_holds(client, make_gym):
    g = make_gym("free")
    code = client.patch(f"{J}/form", headers=g["headers"], json={"enabled": True}).json()["code"]
    with SessionLocal() as db:
        db.add_all([models.Member(gym_id=g["gym"]["id"], name=f"M{i}", mobile_number=str(9000000000 + i), join_date=datetime.now(UTC).date()) for i in range(50)])
        db.commit()
    fill(client, {"code": code})
    row = client.get(J, headers=g["headers"]).json()[0]
    assert client.post(f"{J}/{row['id']}/approve", headers=g["headers"], json={}).status_code == 402
    assert len(client.get(J, headers=g["headers"]).json()) == 1


def test_rejected_and_unanswered_forms_are_deleted(client, gym):
    fill(client, gym)
    row = only(client, gym)
    assert client.post(f"{J}/{row['id']}/reject", headers=gym["headers"]).status_code == 204
    fill(client, gym)
    row = only(client, gym)
    with SessionLocal() as db:
        db.get(models.JoinRequest, row["id"]).created_at = datetime.now(UTC) - timedelta(days=31)
        db.commit()
    daily.run()
    with SessionLocal() as db:
        assert db.scalar(select(models.JoinRequest).where(models.JoinRequest.gym_id == gym["gym"]["id"])) is None


def test_other_gyms_and_roles_are_kept_out(client, gym, gym_b, auth):
    fill(client, gym)
    row = only(client, gym)
    assert client.get(J, headers=gym_b["headers"]).json() == []
    for action in ("approve", "reject"):
        assert client.post(f"{J}/{row['id']}/{action}", headers=gym_b["headers"], json={}).status_code == 404
    other_plan = client.get(f"{API}/membership-plans", headers=gym_b["headers"]).json()[0]["id"]
    assert client.post(f"{J}/{row['id']}/approve", headers=gym["headers"], json={"plan_id": other_plan}).status_code == 404
    assert only(client, gym)
    assert client.get(J, headers=auth("trainer@gymflow.example.com")).status_code == 403
    assert client.patch(f"{J}/form", headers=auth("reception@gymflow.example.com"), json={"enabled": True}).status_code == 403
    assert client.get(J).status_code == 401


def test_too_many_forms_from_one_network(client, gym):
    codes = [fill(client, gym).status_code for _ in range(31)]
    assert codes == [201] * 30 + [429]


@pytest.mark.skipif(engine.dialect.name != "postgresql", reason="SQLite has no row locks")
def test_two_desks_approving_at_once_make_one_member(client, gym):
    fill(client, gym)
    row = only(client, gym)
    barrier, codes = threading.Barrier(3), []

    def approve():
        barrier.wait()
        codes.append(client.post(f"{J}/{row['id']}/approve", headers=gym["headers"], json={"plan_id": gym["plans"]["Monthly"]["id"]}).status_code)

    threads = [threading.Thread(target=approve) for _ in range(3)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sorted(codes) == [200, 404, 404]
    assert len(client.get(f"{API}/members", headers=gym["headers"]).json()) == 1


def test_a_zero_byte_in_a_public_form_is_refused_not_a_crash(client, gym):
    """PostgreSQL can't hold a zero byte in text; SQLite can."""
    r = fill(client, gym, name="Ra\x00vi")
    assert r.status_code == (422 if engine.dialect.name == "postgresql" else 201), r.text
    r = client.get(f"{API}/public/join/ab%00cd")
    assert r.status_code == (422 if engine.dialect.name == "postgresql" else 404), r.text


def test_a_blank_name_keeps_the_one_on_the_form(client, gym):
    fill(client, gym)
    r = client.post(f"{J}/{only(client, gym)['id']}/approve", headers=gym["headers"], json={"name": "   "})
    assert r.status_code == 200 and r.json()["member"]["name"] == "Imran Ali", r.text
