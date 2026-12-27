"""Browser sessions in httpOnly cookies, CSRF header, logout that really ends a session,
failed logins counted in the database."""

import itertools

import pytest
from fastapi.testclient import TestClient

API = "/api/v1"
BROWSER = {"X-Requested-With": "gymflow"}
OWNER = {"email": "owner@gymflow.example.com", "password": "password123"}
_n = itertools.count(1)


def browser():
    from app.main import app
    return TestClient(app)


@pytest.fixture
def own_login(client, auth):
    """A throwaway gym owner, so logging out doesn't end the shared demo sessions."""
    i = next(_n)
    email = f"session-owner-{i}@example.com"
    r = client.post(f"{API}/gyms/onboard", headers=auth("admin@gymflow.example.com"), json={
        "name": f"Session Gym {i}", "owner_name": "Sam Owner", "email": f"session-gym-{i}@example.com", "mobile": "+91 90000 44444",
        "owner_email": email, "owner_password": "session-pass-1", "create_default_plans": False})
    assert r.status_code == 201, r.text
    return {"email": email, "password": "session-pass-1"}


def test_browser_login_uses_httponly_cookies_not_body_tokens():
    c = browser()
    r = c.post(f"{API}/auth/login", json=OWNER, headers=BROWSER)
    assert r.status_code == 200
    assert r.json() == {"token_type": "cookie"}  # nothing a script could steal
    cookies = r.headers.get_list("set-cookie")
    access = next(h for h in cookies if h.startswith("gf_access="))
    refresh = next(h for h in cookies if h.startswith("gf_refresh="))
    assert "HttpOnly" in access and "SameSite=lax" in access and "Path=/" in access
    assert "HttpOnly" in refresh and "Path=/api/v1/auth" in refresh
    assert c.get(f"{API}/auth/me").json()["email"] == OWNER["email"]


def test_cookie_writes_need_the_csrf_header():
    c = browser()
    c.post(f"{API}/auth/login", json=OWNER, headers=BROWSER)
    body = {"name": "Csrf Test", "mobile_number": "9000011111", "join_date": "2026-12-01"}
    forged = c.post(f"{API}/members", json=body)  # what a cross-site form could send
    assert forged.status_code == 403
    ok = c.post(f"{API}/members", json=body, headers=BROWSER)
    assert ok.status_code == 201


def test_cookie_refresh_and_logout_end_the_session(own_login):
    c = browser()
    c.post(f"{API}/auth/login", json=own_login, headers=BROWSER)
    stolen_access = c.cookies.get("gf_access")
    assert c.post(f"{API}/auth/refresh", headers=BROWSER).json() == {"token_type": "cookie"}
    out = c.post(f"{API}/auth/logout", headers=BROWSER)
    assert out.status_code == 204
    assert c.get(f"{API}/auth/me").status_code == 401  # cookies cleared
    # A copy of the old token no longer works either: logout bumps token_version.
    other = browser()
    assert other.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {stolen_access}"}).status_code == 401
    assert other.post(f"{API}/auth/refresh", headers=BROWSER).status_code == 401


def test_api_clients_still_get_bearer_tokens_and_can_log_out(client, own_login):
    tokens = client.post(f"{API}/auth/login", json=own_login).json()
    bearer = {"Authorization": f"Bearer {tokens['access_token']}"}
    assert client.get(f"{API}/auth/me", headers=bearer).status_code == 200
    assert client.post(f"{API}/auth/logout", json={"refresh_token": tokens["refresh_token"]}).status_code == 204
    assert client.get(f"{API}/auth/me", headers=bearer).status_code == 401
    assert client.post(f"{API}/auth/refresh", json={"refresh_token": tokens["refresh_token"]}).status_code == 401


def test_failed_logins_are_shared_by_every_replica(client):
    """Two limiter objects (two API processes) see the same failures, because they live in the database."""
    from app.core.database import SessionLocal
    from app.core.security import LoginRateLimiter
    a, b = LoginRateLimiter(3, 900), LoginRateLimiter(3, 900)
    with SessionLocal() as db:
        for _ in range(3):
            a.record_failure(db, "10.0.0.9:someone@example.com")
        assert b.is_blocked(db, "10.0.0.9:someone@example.com")
        assert not b.is_blocked(db, "10.0.0.9:other@example.com")
