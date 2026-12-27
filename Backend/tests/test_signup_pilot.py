"""Self sign-up from the website, and the pilot (pricing switched off): every gym
gets every feature with no limits and no prices."""

import pytest

API = "/api/v1"
BROWSER = {"X-Requested-With": "XMLHttpRequest"}


def signup_body(n: int, **extra) -> dict:
    return {
        "gym_name": f"Fitness Point {n}", "city": "Bareilly", "owner_name": "Ravi Kumar", "mobile": "98765 43210",
        "email": f"ravi{n}@fitnesspoint.example.com", "password": "strong-pass-1", "accept_terms": True, **extra,
    }


@pytest.fixture
def pilot(monkeypatch):
    from app.core.config import get_settings
    monkeypatch.setattr(get_settings(), "pricing_enabled", False)


def test_owner_signs_up_and_lands_in_their_own_gym(client):
    from fastapi.testclient import TestClient

    from app.main import app
    browser = TestClient(app)  # own cookie jar
    r = browser.post(f"{API}/auth/signup", headers=BROWSER, json=signup_body(1))
    assert r.status_code == 201, r.text
    assert r.json() == {"token_type": "cookie"} and "gf_access" in r.cookies
    me = browser.get(f"{API}/auth/me").json()
    assert me["role"]["name"] == "gym_owner" and me["gym"]["name"] == "Fitness Point 1" and me["gym"]["language"] == "hi"
    plans = browser.get(f"{API}/membership-plans").json()
    assert [p["name"] for p in plans] == ["Monthly", "Quarterly", "Half Yearly", "Annual"]
    assert browser.get(f"{API}/members").json() == []  # nothing from the demo gym leaks in
    log = browser.get(f"{API}/audit").json()
    assert any(e["action"] == "gym.signup" for e in log)


def test_signup_api_clients_get_tokens_and_emails_are_unique(client):
    r = client.post(f"{API}/auth/signup", json=signup_body(2))
    assert r.status_code == 201 and r.json()["access_token"]
    again = client.post(f"{API}/auth/signup", json=signup_body(3, email="RAVI2@fitnesspoint.example.com"))
    assert again.status_code == 409 and "Sign in" in again.json()["detail"]
    demo = client.post(f"{API}/auth/signup", json=signup_body(4, email="owner@gymflow.example.com"))
    assert demo.status_code == 409


def test_signup_needs_terms_and_real_fields(client):
    assert client.post(f"{API}/auth/signup", json=signup_body(5, accept_terms=False)).status_code == 422
    assert client.post(f"{API}/auth/signup", json=signup_body(6, password="short")).status_code == 422
    assert client.post(f"{API}/auth/signup", json=signup_body(7, mobile="call me maybe")).status_code == 422
    assert client.post(f"{API}/auth/signup", json=signup_body(8, gym_name="  ")).status_code == 422


def test_signup_drops_bots_and_floods(client):
    bot = client.post(f"{API}/auth/signup", json=signup_body(9, website="http://spam.example"))
    assert bot.status_code == 201 and "access_token" not in bot.json()
    assert client.post(f"{API}/auth/login", json={"email": "ravi9@fitnesspoint.example.com", "password": "strong-pass-1"}).status_code == 401
    codes = [client.post(f"{API}/auth/signup", json=signup_body(10 + i)).status_code for i in range(3)]
    assert codes[-1] == 429


def test_signup_can_be_closed(client, monkeypatch):
    from app.core.config import get_settings
    monkeypatch.setattr(get_settings(), "self_signup_enabled", False)
    r = client.post(f"{API}/auth/signup", json=signup_body(20))
    assert r.status_code == 403 and "demo" in r.json()["detail"]
    assert client.get(f"{API}/public/meta").json()["signup_enabled"] is False


def test_pilot_unlocks_everything_without_limits_or_prices(client, auth, pilot):
    from app.core.config import get_settings
    get_settings().platform_upi_id = "gymflow@upi"
    try:
        r = client.post(f"{API}/auth/signup", json=signup_body(30))
        h = {"Authorization": f"Bearer {r.json()['access_token']}"}
        status = client.get(f"{API}/gyms/me/subscription", headers=h).json()
        assert status["pricing_enabled"] is False and status["effective_tier"] == "pilot"
        assert status["member_limit"] is None and status["staff_limit"] is None and status["pay_links"] == {}
        assert {"whatsapp_reminders", "upi_links", "reports_export"} <= set(status["features"])
        assert client.get(f"{API}/public/meta").json()["pricing_enabled"] is False
        # Paid-only features work, and more staff than Starter allows can be added.
        assert client.get(f"{API}/reports/members.csv", headers=h).status_code == 200
        for i in range(3):
            body = {"name": f"Desk {i}", "email": f"desk{i}@fp30.example.com", "password": "desk-pass-1", "role": "receptionist"}
            assert client.post(f"{API}/users", headers=h, json=body).status_code == 201
    finally:
        get_settings().platform_upi_id = ""


def test_a_suspended_gym_cannot_sign_in_until_reactivated(client, auth):
    r = client.post(f"{API}/auth/signup", json=signup_body(40))
    gym_id = client.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {r.json()['access_token']}"}).json()["gym_id"]
    refresh = r.json()["refresh_token"]
    admin = auth("admin@gymflow.example.com")
    assert client.patch(f"{API}/gyms/{gym_id}/status?status=suspended", headers=admin).status_code == 200
    creds = {"email": "ravi40@fitnesspoint.example.com", "password": "strong-pass-1"}
    paused = client.post(f"{API}/auth/login", json=creds)
    assert paused.status_code == 403 and "paused" in paused.json()["detail"]
    assert client.post(f"{API}/auth/login", json={**creds, "password": "wrong-pass-1"}).status_code == 401  # no hint without the password
    assert client.post(f"{API}/auth/refresh", json={"refresh_token": refresh}).status_code == 403
    assert client.patch(f"{API}/gyms/{gym_id}/status?status=active", headers=admin).status_code == 200
    assert client.post(f"{API}/auth/login", json=creds).status_code == 200


def test_visits_come_with_member_names(client, auth):
    h = auth()
    rows = client.get(f"{API}/attendance?limit=5", headers=h).json()
    assert rows and all(r["member_name"] for r in rows)
