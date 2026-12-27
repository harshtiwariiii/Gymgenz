"""Test setup. SQLite by default; set TEST_DATABASE_URL to run the same suite on
PostgreSQL (CI does both). The database is wiped and rebuilt by the migrations."""

import os
from pathlib import Path

os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", "sqlite:///./test_gymflow.db")
os.environ["JWT_SECRET_KEY"] = "test-secret"
os.environ["SEED_DEMO"] = "true"
# The plan limits are tested with pricing on; test_signup_pilot.py covers the pilot (off).
os.environ["PRICING_ENABLED"] = "true"
# Real deployments use 600,000 iterations; tests use fewer so the suite stays fast.
os.environ.setdefault("PASSWORD_HASH_ITERATIONS", "1000")

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

BACKEND = Path(__file__).resolve().parents[1]


def _migrate() -> None:
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "alembic"))
    cfg.attributes["configure_logger"] = False
    command.upgrade(cfg, "head")


def _wipe() -> None:
    from app.core.database import engine
    engine.dispose()
    if engine.dialect.name == "postgresql":
        from sqlalchemy import text
        with engine.begin() as conn:
            conn.execute(text("DROP SCHEMA public CASCADE"))
            conn.execute(text("CREATE SCHEMA public"))
    else:
        db_file = BACKEND / "test_gymflow.db"
        if db_file.exists():
            db_file.unlink()


@pytest.fixture(scope="session", autouse=True)
def database():
    from app.core.database import engine
    _wipe()
    _migrate()  # the schema comes from the migration, not create_all
    from app import seed
    seed.run()
    yield
    engine.dispose()


@pytest.fixture(autouse=True)
def reset_rate_limiter(database):
    from app.core.database import SessionLocal
    from app.core.security import login_limiter
    with SessionLocal() as db:
        login_limiter.reset(db)
    yield
    with SessionLocal() as db:
        login_limiter.reset(db)


@pytest.fixture(scope="session")
def client(database):
    from app.main import app
    return TestClient(app)


@pytest.fixture(scope="session")
def auth(client):
    cache: dict[str, dict] = {}

    def headers(email: str = "owner@gymflow.example.com", password: str = "password123") -> dict:
        if email not in cache:
            response = client.post("/api/v1/auth/login", json={"email": email, "password": password})
            assert response.status_code == 200, response.text
            cache[email] = {"Authorization": f"Bearer {response.json()['access_token']}"}
        return cache[email]

    return headers


@pytest.fixture(scope="session")
def gym_b(client, auth):
    """A second tenant, created through the onboarding API, with one member."""
    admin = auth("admin@gymflow.example.com")
    response = client.post("/api/v1/gyms/onboard", headers=admin, json={
        "name": "Other Gym", "owner_name": "Bina Owner", "email": "other-gym@example.com", "mobile": "+91 90000 99999",
        "city": "Moradabad", "owner_email": "owner-b@example.com", "owner_password": "password-b-123",
    })
    assert response.status_code == 201, response.text
    # Basic plan, so paid-feature checks don't hide the tenant checks under test.
    paid = client.post(f"/api/v1/gyms/{response.json()['id']}/subscription", headers=admin, json={
        "tier": "basic", "months": 1, "amount": "299", "paid_on": "2026-12-01", "reference": "SUB-GYM-B"})
    assert paid.status_code == 201, paid.text
    headers_b = auth("owner-b@example.com", "password-b-123")
    member = client.post("/api/v1/members", headers=headers_b, json={"name": "Bhavya B", "mobile_number": "9876500000", "join_date": "2026-12-01"})
    assert member.status_code == 201, member.text
    return {"gym": response.json(), "headers": headers_b, "member": member.json()}


@pytest.fixture(scope="session")
def make_gym(client, auth):
    """Factory for a fresh tenant with its own owner, so a test can change settings,
    plans or sessions without touching the shared demo gym."""
    import itertools
    counter = itertools.count(1)

    def make(tier: str = "pro", **gym_fields) -> dict:
        i = next(counter)
        admin = auth("admin@gymflow.example.com")
        owner = {"email": f"fresh-owner-{i}@example.com", "password": f"fresh-pass-{i}-ok"}
        r = client.post("/api/v1/gyms/onboard", headers=admin, json={
            "name": f"Fresh Gym {i}", "owner_name": "Faiz Owner", "email": f"fresh-gym-{i}@example.com", "mobile": "+91 90000 55555",
            "owner_email": owner["email"], "owner_password": owner["password"], **gym_fields})
        assert r.status_code == 201, r.text
        gym = r.json()
        if tier != "free":
            paid = client.post(f"/api/v1/gyms/{gym['id']}/subscription", headers=admin, json={
                "tier": tier, "months": 1, "amount": "599" if tier == "pro" else "299", "paid_on": "2026-12-01", "reference": f"SUB-FRESH-{i}"})
            assert paid.status_code == 201, paid.text
        login = client.post("/api/v1/auth/login", json=owner)
        assert login.status_code == 200, login.text
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        plans = {p["name"]: p for p in client.get("/api/v1/membership-plans", headers=headers).json()}
        return {"gym": gym, "headers": headers, "owner": owner, "plans": plans, "admin": admin}

    return make
