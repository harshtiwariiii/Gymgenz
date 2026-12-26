"""Accounts and sessions: first admin, password change and reset, staff logins the
owner controls, one-time refresh tokens, login limits and timing, response headers."""

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from app import models
from app.core.database import SessionLocal
from app.core.security import LoginRateLimiter, hash_password, verify_password

API = "/api/v1"
BROWSER = {"X-Requested-With": "gymflow"}


def _login(client, email, password):
    return client.post(f"{API}/auth/login", json={"email": email, "password": password})


def _bearer(r):
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


# 1. First admin without the demo seed ------------------------------------------

def test_bootstrap_admin_is_created_once():
    from app.seed import seed_admin, seed_reference
    with SessionLocal() as db:
        roles = seed_reference(db)
        # The demo admin already exists, so nothing new is created and nothing is changed.
        assert seed_admin(db, roles, "ops@example.com", "a-long-admin-password") is False
        assert db.query(models.User).filter_by(email="ops@example.com").count() == 0
        # With no admin at all, the env pair creates exactly one.
        admins = db.query(models.User).filter_by(role_id=roles["super_admin"].id).all()
        for a in admins:
            a.role_id = roles["gym_owner"].id
        db.flush()
        try:
            assert seed_admin(db, roles, "ops@example.com", "a-long-admin-password") is True
            assert seed_admin(db, roles, "ops2@example.com", "another-long-password") is False
            created = db.query(models.User).filter_by(email="ops@example.com").one()
            assert verify_password("a-long-admin-password", created.password_hash)
        finally:
            db.rollback()
            for a in db.query(models.User).filter(models.User.email == "ops@example.com"):
                db.delete(a)
            for a in admins:
                a.role_id = roles["super_admin"].id
            db.commit()


# 2. Passwords -------------------------------------------------------------------

def test_change_password_signs_out_other_devices(client, make_gym):
    g = make_gym("free")
    email, old = g["owner"]["email"], g["owner"]["password"]
    other_device = _bearer(_login(client, email, old))
    this = _login(client, email, old)
    wrong = client.post(f"{API}/auth/change-password", headers=_bearer(this), json={"current_password": "nope", "new_password": "brand-new-pass"})
    assert wrong.status_code == 400
    ok = client.post(f"{API}/auth/change-password", headers=_bearer(this), json={"current_password": old, "new_password": "brand-new-pass"})
    assert ok.status_code == 200 and ok.json()["access_token"]
    assert client.get(f"{API}/auth/me", headers=_bearer(ok)).status_code == 200  # this device continues
    assert client.get(f"{API}/auth/me", headers=other_device).status_code == 401  # the other is signed out
    assert _login(client, email, old).status_code == 401
    assert _login(client, email, "brand-new-pass").status_code == 200


def test_forgot_and_reset_password_by_email(client, make_gym, monkeypatch):
    from app.services import mailer
    sent = []
    monkeypatch.setattr(mailer, "transport", lambda message: sent.append(message))
    g = make_gym("free")
    email = g["owner"]["email"]

    unknown = client.post(f"{API}/auth/forgot-password", json={"email": "nobody-here@example.com"})
    known = client.post(f"{API}/auth/forgot-password", json={"email": email})
    assert unknown.status_code == known.status_code == 202
    assert unknown.json() == known.json()  # same answer: can't be used to find accounts
    assert len(sent) == 1 and sent[0]["To"] == email
    body = sent[0].get_content()
    token = body.split("reset-password?token=")[1].split()[0]

    with SessionLocal() as db:  # stored hashed, never as sent
        assert db.query(models.PasswordResetToken).filter_by(token_hash=token).count() == 0

    assert client.post(f"{API}/auth/reset-password", json={"token": "x" * 30, "new_password": "reset-pass-123"}).status_code == 400
    assert client.post(f"{API}/auth/reset-password", json={"token": token, "new_password": "reset-pass-123"}).status_code == 204
    assert client.post(f"{API}/auth/reset-password", json={"token": token, "new_password": "again-pass-123"}).status_code == 400  # one use
    assert _login(client, email, "reset-pass-123").status_code == 200
    assert client.get(f"{API}/auth/me", headers=g["headers"]).status_code == 401  # old sessions ended


def test_reset_links_expire(client, make_gym, monkeypatch):
    from app.services import mailer
    sent = []
    monkeypatch.setattr(mailer, "transport", lambda message: sent.append(message))
    g = make_gym("free")
    client.post(f"{API}/auth/forgot-password", json={"email": g["owner"]["email"]})
    token = sent[0].get_content().split("token=")[1].split()[0]
    with SessionLocal() as db:
        for row in db.query(models.PasswordResetToken):
            row.expires_at = datetime.now(UTC) - timedelta(minutes=1)
        db.commit()
    assert client.post(f"{API}/auth/reset-password", json={"token": token, "new_password": "late-pass-123"}).status_code == 400


def test_owner_disables_and_resets_staff(client, make_gym):
    g = make_gym("basic")
    h = g["headers"]
    staff = client.post(f"{API}/users", headers=h, json={"name": "Desk Deepa", "email": "desk-deepa@example.com", "password": "desk-pass-1", "role": "receptionist"}).json()
    session = _bearer(_login(client, "desk-deepa@example.com", "desk-pass-1"))
    assert client.get(f"{API}/members", headers=session).status_code == 200

    off = client.patch(f"{API}/users/{staff['id']}", headers=h, json={"is_active": False})
    assert off.status_code == 200 and off.json()["is_active"] is False
    assert client.get(f"{API}/members", headers=session).status_code == 401  # fired today, out today
    assert _login(client, "desk-deepa@example.com", "desk-pass-1").status_code == 401

    back = client.patch(f"{API}/users/{staff['id']}", headers=h, json={"is_active": True, "password": "desk-pass-2", "role": "trainer"})
    assert back.json()["role"]["name"] == "trainer"
    assert _login(client, "desk-deepa@example.com", "desk-pass-2").status_code == 200

    owner_id = client.get(f"{API}/auth/me", headers=h).json()["id"]
    assert client.patch(f"{API}/users/{owner_id}", headers=h, json={"is_active": False}).status_code == 403
    names = [u["role"]["name"] for u in client.get(f"{API}/users", headers=h).json()]
    assert "member" not in names


def test_admin_resets_a_locked_out_owner(client, make_gym):
    g = make_gym("free")
    r = client.post(f"{API}/gyms/{g['gym']['id']}/owner-password", headers=g["admin"], json={"new_password": "support-set-pass"})
    assert r.status_code == 204
    assert client.get(f"{API}/auth/me", headers=g["headers"]).status_code == 401
    fresh = _login(client, g["owner"]["email"], "support-set-pass")
    assert fresh.status_code == 200
    assert client.post(f"{API}/gyms/{g['gym']['id']}/owner-password", headers=_bearer(fresh), json={"new_password": "x" * 10}).status_code == 403


# 13. Login hardening -------------------------------------------------------------

def test_unknown_email_costs_a_password_check(client, monkeypatch):
    from app.services import auth_service
    calls = []
    monkeypatch.setattr(auth_service, "burn_password_check", lambda pw: calls.append(pw))
    assert _login(client, "no-such-user@example.com", "whatever-1").status_code == 401
    assert calls == ["whatever-1"]


def test_weak_old_hash_is_upgraded_at_login(client, make_gym):
    from app.core import security
    g = make_gym("free")
    email, pw = g["owner"]["email"], g["owner"]["password"]
    weaker = max(1, security.settings.password_hash_iterations // 2)
    with SessionLocal() as db:
        db.query(models.User).filter_by(email=email).one().password_hash = hash_password(pw, iterations=weaker)
        db.commit()
    assert _login(client, email, pw).status_code == 200
    with SessionLocal() as db:
        stored = db.query(models.User).filter_by(email=email).one().password_hash
    assert stored.split("$")[1] == str(security.settings.password_hash_iterations)


def test_hashes_from_before_the_iteration_field_still_verify():
    import hashlib

    from app.core import security
    digest = hashlib.pbkdf2_hmac("sha256", b"old-password", b"salt123", security.LEGACY_ITERATIONS).hex()
    legacy = f"pbkdf2_sha256$salt123${digest}"
    assert verify_password("old-password", legacy) and not verify_password("wrong", legacy)


def test_limits_per_email_across_ips_and_per_ip_across_emails():
    limiter = LoginRateLimiter(max_attempts=3, window_seconds=900, max_per_email=5, max_per_ip=6)
    with SessionLocal() as db:
        for i in range(5):  # five different IPs, one account
            limiter.record_login_failure(db, f"10.0.0.{i}", "target@example.com")
        assert limiter.login_blocked(db, "10.9.9.9", "target@example.com")  # a fresh IP is still blocked
        for i in range(6):  # one IP, six accounts
            limiter.record_login_failure(db, "10.1.1.1", f"user{i}@example.com")
        assert limiter.login_blocked(db, "10.1.1.1", "new-person@example.com")
        assert not limiter.login_blocked(db, "10.2.2.2", "new-person@example.com")
        limiter.reset(db)


# 14. One-time refresh tokens -------------------------------------------------------

def test_refresh_tokens_rotate_and_reuse_ends_every_session(client, make_gym, monkeypatch):
    from app.services import auth_service
    g = make_gym("free")
    first = _login(client, g["owner"]["email"], g["owner"]["password"]).json()
    second = client.post(f"{API}/auth/refresh", json={"refresh_token": first["refresh_token"]})
    assert second.status_code == 200 and second.json()["refresh_token"] != first["refresh_token"]
    # Within a few seconds (two tabs at once) the old token still works once more.
    assert client.post(f"{API}/auth/refresh", json={"refresh_token": first["refresh_token"]}).status_code == 200
    # Later, the old token coming back means it was copied: every session ends.
    monkeypatch.setattr(auth_service, "REUSE_GRACE_SECONDS", -1)
    stolen = client.post(f"{API}/auth/refresh", json={"refresh_token": first["refresh_token"]})
    assert stolen.status_code == 401
    assert client.post(f"{API}/auth/refresh", json={"refresh_token": second.json()["refresh_token"]}).status_code == 401
    assert client.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {second.json()['access_token']}"}).status_code == 401
    audit = client.get(f"{API}/audit", headers=_bearer(_login(client, g["owner"]["email"], g["owner"]["password"]))).json()
    assert any(a["action"] == "auth.refresh_reuse" for a in audit)


# 15. Headers and logs -------------------------------------------------------------

def test_security_headers_and_safe_request_ids(client):
    r = client.get("/health", headers={"X-Request-Id": "ok-id-123"})
    assert r.headers["x-request-id"] == "ok-id-123"
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"
    assert "default-src 'none'" in r.headers["content-security-policy"]
    forged = client.get("/health", headers={"X-Request-Id": 'x","status":200,"admin":"yes'})
    assert forged.headers["x-request-id"] != 'x","status":200,"admin":"yes'
    assert len(forged.headers["x-request-id"]) == 12
    auth_reply = client.post(f"{API}/auth/login", json={"email": "a@example.com", "password": "b"})
    assert auth_reply.headers["cache-control"] == "no-store"


def test_browser_refresh_keeps_working_with_rotation(make_gym):
    from app.main import app
    g = make_gym("free")
    c = TestClient(app)
    c.post(f"{API}/auth/login", json=g["owner"], headers=BROWSER)
    for _ in range(3):
        assert c.post(f"{API}/auth/refresh", headers=BROWSER).status_code == 200
    assert c.get(f"{API}/auth/me").status_code == 200


def test_operator_cli_creates_admins_and_resets_passwords(client, monkeypatch):
    from app import cli
    monkeypatch.setenv("NEW_PASSWORD", "cli-admin-password-1")
    cli.main(["create-admin", "cli-admin@example.com"])
    first = _login(client, "cli-admin@example.com", "cli-admin-password-1")
    assert first.status_code == 200 and client.get(f"{API}/auth/me", headers=_bearer(first)).json()["role"]["name"] == "super_admin"
    monkeypatch.setenv("NEW_PASSWORD", "cli-admin-password-2")
    cli.main(["reset-password", "cli-admin@example.com"])
    assert client.get(f"{API}/auth/me", headers=_bearer(first)).status_code == 401
    assert _login(client, "cli-admin@example.com", "cli-admin-password-2").status_code == 200
    monkeypatch.setenv("NEW_PASSWORD", "short")
    import pytest
    with pytest.raises(SystemExit):
        cli.main(["reset-password", "cli-admin@example.com"])
