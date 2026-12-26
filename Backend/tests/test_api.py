"""Core flows: auth, dashboard, members, memberships, attendance, payments, RBAC."""

import dataclasses

API = "/api/v1"


def test_login_me_and_refresh(client, auth):
    me = client.get(f"{API}/auth/me", headers=auth())
    assert me.status_code == 200
    assert me.json()["role"]["name"] == "gym_owner"
    assert me.json()["gym"]["timezone"] == "Asia/Kolkata"
    tokens = client.post(f"{API}/auth/login", json={"email": "owner@gymflow.example.com", "password": "password123"}).json()
    refreshed = client.post(f"{API}/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert refreshed.status_code == 200
    # An access token can't be used as a refresh token, and vice versa.
    assert client.post(f"{API}/auth/refresh", json={"refresh_token": tokens["access_token"]}).status_code == 401
    assert client.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {tokens['refresh_token']}"}).status_code == 401


def test_login_rate_limit(client):
    for _ in range(5):
        assert client.post(f"{API}/auth/login", json={"email": "owner@gymflow.example.com", "password": "wrong"}).status_code == 401
    blocked = client.post(f"{API}/auth/login", json={"email": "owner@gymflow.example.com", "password": "password123"})
    assert blocked.status_code == 429


def test_dashboard_summary(client, auth):
    body = client.get(f"{API}/dashboard/summary", headers=auth()).json()
    assert body["total_members"] >= 3
    assert body["dues_outstanding"] == "1199.00"  # money is an exact decimal string (B8)


def test_member_crud_search_and_clear_field(client, auth):
    payload = {"name": "Test Member", "mobile_number": "+91 99999 00000", "email": "test.member@example.com", "address": "Test Address", "join_date": "2026-06-14"}
    created = client.post(f"{API}/members", json=payload, headers=auth())
    assert created.status_code == 201, created.text
    member_id = created.json()["id"]
    assert any(r["id"] == member_id for r in client.get(f"{API}/members?q=test", headers=auth()).json())
    updated = client.put(f"{API}/members/{member_id}", json={"status": "inactive", "address": None}, headers=auth())
    assert updated.json()["status"] == "inactive"
    assert updated.json()["address"] is None  # B7: null clears an optional field
    assert client.patch(f"{API}/members/{member_id}", json={"name": None}, headers=auth()).status_code == 422
    assert client.delete(f"{API}/members/{member_id}", headers=auth()).status_code == 204
    assert all(r["id"] != member_id for r in client.get(f"{API}/members", headers=auth()).json())
    assert client.get(f"{API}/members?status=archived", headers=auth()).json()[0]["status"] == "archived"


def test_membership_expiry_uses_calendar_months(client, auth):
    member = client.post(f"{API}/members", headers=auth(), json={"name": "Calendar Chetan", "mobile_number": "9333300001", "join_date": "2026-01-15"}).json()
    annual = next(p for p in client.get(f"{API}/membership-plans", headers=auth()).json() if p["name"] == "Annual")
    ms = client.post(f"{API}/memberships", headers=auth(), json={"member_id": member["id"], "plan_id": annual["id"], "start_date": "2026-01-15"})
    assert ms.status_code == 201, ms.text
    assert ms.json()["expiry_date"] == "2027-01-14"  # B11: 12 calendar months, not 360 days
    assert ms.json()["plan_name"] == "Annual"


def test_attendance_qr_flow(client, auth):
    members = client.get(f"{API}/members", headers=auth()).json()
    check_in = client.post(f"{API}/attendance/check-in", json={"qr_token": members[0]["qr_token"]}, headers=auth())
    assert check_in.status_code == 201
    assert check_in.json()["member_name"] == members[0]["name"]
    check_out = client.post(f"{API}/attendance/check-out", json={"attendance_id": check_in.json()["id"]}, headers=auth())
    assert check_out.status_code == 200
    assert check_out.json()["duration_minutes"] >= 1


def test_payment_due_is_computed_by_server(client, auth):
    member = client.get(f"{API}/members", headers=auth()).json()[0]
    created = client.post(f"{API}/payments", headers=auth("reception@gymflow.example.com"), json={
        "member_id": member["id"], "amount": "999.00", "paid_amount": "500.00", "payment_date": "2026-12-01", "payment_method": "upi", "reference": "UPI-REF-1"})
    assert created.status_code == 201, created.text
    assert created.json()["due_amount"] == "499.00"
    dup = client.post(f"{API}/payments", headers=auth(), json={
        "member_id": member["id"], "amount": "1", "paid_amount": "1", "payment_date": "2026-12-01", "payment_method": "upi", "reference": "UPI-REF-1"})
    assert dup.status_code == 409
    over = client.post(f"{API}/payments", headers=auth(), json={
        "member_id": member["id"], "amount": "100", "paid_amount": "200", "payment_date": "2026-12-01", "payment_method": "cash"})
    assert over.status_code == 422
    history = client.get(f"{API}/payments/history?member_id={member['id']}&limit=1", headers=auth()).json()
    assert len(history) == 1 and history[0]["member_id"] == member["id"]


def test_upi_link(client, auth):
    member = client.get(f"{API}/members", headers=auth()).json()[0]
    link = client.get(f"{API}/payments/upi-link?member_id={member['id']}&amount=999", headers=auth()).json()
    assert link["upi_uri"].startswith("upi://pay?pa=gymflowdemo%40upi")
    assert "am=999.00" in link["upi_uri"] and "cu=INR" in link["upi_uri"]


def test_rbac(client, auth):
    member = auth("member@gymflow.example.com")
    assert client.get(f"{API}/members", headers=member).status_code == 403
    assert client.get(f"{API}/payments", headers=auth("trainer@gymflow.example.com")).status_code == 403
    assert client.post(f"{API}/membership-plans", headers=auth("reception@gymflow.example.com"), json={"name": "Monthly", "duration_months": 1, "price": "1"}).status_code == 403
    # Super admin must pick a gym explicitly.
    admin = auth("admin@gymflow.example.com")
    assert client.get(f"{API}/members", headers=admin).status_code == 400
    gym_id = client.get(f"{API}/auth/me", headers=auth()).json()["gym_id"]
    assert client.get(f"{API}/members", headers={**admin, "X-Gym-Id": gym_id}).status_code == 200


def test_member_self_service(client, auth):
    member = auth("member@gymflow.example.com")
    profile = client.get(f"{API}/me/profile", headers=member)
    assert profile.status_code == 200, profile.text
    assert profile.json()["member"]["name"] == "Neha Kapoor"
    assert profile.json()["membership"]["plan_name"] in {"Monthly", "Annual"}
    qr = client.get(f"{API}/me/qr.svg", headers=member)
    assert qr.status_code == 200 and qr.text.startswith("<svg")
    # Without the namespace browsers show a broken image.
    assert 'xmlns="http://www.w3.org/2000/svg"' in qr.text
    assert client.get(f"{API}/me/payments", headers=member).status_code == 200


def test_subscription_member_limit(client, auth):
    admin = auth("admin@gymflow.example.com")
    onboard = client.post(f"{API}/gyms/onboard", headers=admin, json={
        "name": "Tiny Gym", "owner_name": "Tina Owner", "email": "tiny@example.com", "mobile": "+91 90000 12345",
        "owner_email": "tiny-owner@example.com", "owner_password": "tiny-pass-123"})
    assert onboard.status_code == 201, onboard.text
    gym = onboard.json()
    owner = auth("tiny-owner@example.com", "tiny-pass-123")
    from app.core import saas
    original = saas.TIERS["free"]
    saas.TIERS["free"] = dataclasses.replace(original, member_limit=1)
    try:
        first = client.post(f"{API}/members", headers=owner, json={"name": "One", "mobile_number": "9000000001", "join_date": "2026-12-01"})
        second = client.post(f"{API}/members", headers=owner, json={"name": "Two", "mobile_number": "9000000002", "join_date": "2026-12-01"})
    finally:
        saas.TIERS["free"] = original
    assert first.status_code == 201 and second.status_code == 402
    assert gym["subscription_tier"] == "free"
    assert len(client.get(f"{API}/membership-plans", headers=owner).json()) == 4


def test_gym_settings_and_platform_view(client, auth):
    updated = client.patch(f"{API}/gyms/me", headers=auth(), json={"language": "hi", "upi_id": "gymflowdemo@upi"})
    assert updated.status_code == 200 and updated.json()["language"] == "hi"
    client.patch(f"{API}/gyms/me", headers=auth(), json={"language": "en"})
    assert client.patch(f"{API}/gyms/me", headers=auth(), json={"timezone": "Mars/Olympus"}).status_code == 422
    # Odd names are refused too instead of crashing the request (they made ZoneInfo raise ValueError or OSError).
    for odd in (" ", "\x00", "../etc/passwd", "/abs", "Asia/../Kolkata"):
        assert client.patch(f"{API}/gyms/me", headers=auth(), json={"timezone": odd}).status_code == 422, odd
    assert client.get(f"{API}/gyms/me", headers=auth()).json()["timezone"] == "Asia/Kolkata"
    gyms = client.get(f"{API}/gyms", headers=auth("admin@gymflow.example.com")).json()
    assert any(g["name"] == "GymFlow Demo Fitness" and g["member_count"] >= 3 for g in gyms)
    assert len(client.get(f"{API}/gyms/tiers").json()) == 3
