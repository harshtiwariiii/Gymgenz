from datetime import UTC, date, datetime

import pytest

from app.core.config import Settings
from app.core.timeutils import gym_day_bounds_utc, gym_today, membership_expiry
from app.services.messaging import normalize_indian_mobile, whatsapp_link


def test_b5_today_is_computed_in_ist():
    # 01:00 IST on 13 Dec is still 12 Dec in UTC.
    instant = datetime(2026, 12, 12, 19, 30, tzinfo=UTC)
    assert gym_today("Asia/Kolkata", instant) == date(2026, 12, 13)
    start, end = gym_day_bounds_utc("Asia/Kolkata", date(2026, 12, 13))
    assert start == datetime(2026, 12, 12, 18, 30, tzinfo=UTC)
    assert (end - start).total_seconds() == 86400


@pytest.mark.parametrize("start,months,expected", [
    (date(2026, 1, 15), 1, date(2026, 2, 14)),
    (date(2026, 1, 31), 1, date(2026, 2, 27)),
    (date(2026, 1, 1), 12, date(2026, 12, 31)),
    (date(2026, 11, 30), 3, date(2027, 2, 27)),
])
def test_b11_membership_expiry(start, months, expected):
    assert membership_expiry(start, months) == expected


def test_whatsapp_link_normalizes_indian_numbers():
    assert normalize_indian_mobile("+91 98765 11111") == "919876511111"
    assert normalize_indian_mobile("09876511111") == "919876511111"
    assert normalize_indian_mobile("98765") is None
    assert whatsapp_link("9876511111", "Hi Neha") == "https://wa.me/919876511111?text=Hi%20Neha"


def test_b9_refuses_default_secret_outside_dev(monkeypatch):
    monkeypatch.setenv("APP_ENV", "prod")
    monkeypatch.setenv("SEED_DEMO", "false")
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    with pytest.raises(RuntimeError):
        Settings().validate()
    monkeypatch.setenv("JWT_SECRET_KEY", "x" * 40)
    Settings().validate()


def test_prod_refuses_demo_logins(monkeypatch):
    """The demo admin's password is published, so demo data can never start in prod."""
    monkeypatch.setenv("APP_ENV", "prod")
    monkeypatch.setenv("JWT_SECRET_KEY", "x" * 40)
    monkeypatch.setenv("SEED_DEMO", "true")
    with pytest.raises(RuntimeError, match="SEED_DEMO"):
        Settings().validate()
    monkeypatch.delenv("SEED_DEMO")
    assert Settings().seed_demo is False  # off by default outside dev/test
    Settings().validate()
    monkeypatch.setenv("BOOTSTRAP_ADMIN_PASSWORD", "short")
    with pytest.raises(RuntimeError, match="BOOTSTRAP_ADMIN_PASSWORD"):
        Settings().validate()
