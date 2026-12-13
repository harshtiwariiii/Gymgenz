"""Fails if a model changed without a new Alembic migration (B10)."""

from alembic import command
from alembic.config import Config

from tests.conftest import BACKEND


def test_models_match_migrations(database):
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "alembic"))
    cfg.attributes["configure_logger"] = False
    command.check(cfg)  # raises if autogenerate would produce any operation


def test_billing_and_load_backfill_on_existing_rows(tmp_path, monkeypatch):
    """Upgrading a database that already holds rows: linked payments lose their own due,
    invoice dues are recomputed, and bodyweight sets get their load back from the e1RM.
    (Runs on its own SQLite file, so the shared test database is untouched.)"""
    import sqlalchemy as sa

    url = f"sqlite:///{(tmp_path / 'backfill.db').as_posix()}"
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "alembic"))
    cfg.attributes["configure_logger"] = False
    from app.core import config as app_config
    monkeypatch.setattr(app_config.get_settings(), "database_url", url)
    command.upgrade(cfg, "a7c3e9d21b04")
    engine = sa.create_engine(url)
    with engine.begin() as c:
        c.execute(sa.text("INSERT INTO gyms (id, name, owner_name, email, mobile, status) VALUES ('g', 'G', 'O', 'g@example.com', '1', 'active')"))
        c.execute(sa.text("INSERT INTO members (id, gym_id, name, mobile_number, join_date, status, qr_token) VALUES ('m', 'g', 'M', '9', '2026-12-01', 'active', 'q')"))
        c.execute(sa.text("INSERT INTO invoices (id, gym_id, member_id, invoice_number, amount, due_amount, status) VALUES ('i', 'g', 'm', 'INV-1', 2699, 1199, 'partial')"))
        c.execute(sa.text("INSERT INTO payments (id, gym_id, member_id, invoice_id, amount, paid_amount, due_amount, payment_date, payment_method) "
                          "VALUES ('p', 'g', 'm', 'i', 2699, 1500, 1199, '2026-12-01', 'cash')"))
        c.execute(sa.text("INSERT INTO exercises (id, name, primary_muscle, equipment) VALUES ('e', 'Push-up', 'chest', 'bodyweight')"))
        c.execute(sa.text("INSERT INTO workout_sets (id, gym_id, member_id, exercise_id, performed_on, weight_kg, reps, e1rm_kg) "
                          "VALUES ('w', 'g', 'm', 'e', '2026-12-01', 5, 8, 79.80)"))
    command.upgrade(cfg, "head")
    with engine.connect() as c:
        assert c.execute(sa.text("SELECT amount, due_amount, status FROM payments")).one() == (1500, 0, "ok")
        assert c.execute(sa.text("SELECT due_amount, status FROM invoices")).one() == (1199, "partial")
        assert float(c.execute(sa.text("SELECT load_kg FROM workout_sets")).scalar()) == 63.0
    engine.dispose()


def test_body_weights_become_the_first_body_log(tmp_path, monkeypatch):
    """Members who already have a body weight keep it as the first entry of their history."""
    import sqlalchemy as sa

    url = f"sqlite:///{(tmp_path / 'body.db').as_posix()}"
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "alembic"))
    cfg.attributes["configure_logger"] = False
    from app.core import config as app_config
    monkeypatch.setattr(app_config.get_settings(), "database_url", url)
    command.upgrade(cfg, "c4e8b2f61d90")
    engine = sa.create_engine(url)
    with engine.begin() as c:
        c.execute(sa.text("INSERT INTO gyms (id, name, owner_name, email, mobile, status) VALUES ('g', 'G', 'O', 'g@example.com', '1', 'active')"))
        c.execute(sa.text("INSERT INTO members (id, gym_id, name, mobile_number, join_date, status, qr_token, body_weight_kg) "
                          "VALUES ('m', 'g', 'M', '9', '2026-12-01', 'active', 'q', 71.5), ('n', 'g', 'N', '8', '2026-12-01', 'active', 'r', NULL)"))
    command.upgrade(cfg, "head")
    with engine.connect() as c:
        rows = c.execute(sa.text("SELECT member_id, weight_kg FROM body_logs")).all()
        assert [(m, float(w)) for m, w in rows] == [("m", 71.5)]
    command.downgrade(cfg, "c4e8b2f61d90")
    engine.dispose()
