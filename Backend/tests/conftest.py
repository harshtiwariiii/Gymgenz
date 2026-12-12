"""Test setup. SQLite by default; set TEST_DATABASE_URL to run the same suite on
PostgreSQL (CI does both). The database is wiped and rebuilt by the migrations."""

import os
from pathlib import Path

os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", "sqlite:///./test_gymflow.db")
os.environ["JWT_SECRET_KEY"] = "test-secret"
os.environ["SEED_DEMO"] = "true"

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
