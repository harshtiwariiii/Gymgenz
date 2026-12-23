"""Fails if a model changed without a new Alembic migration (B10)."""

import pytest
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


def test_member_photos_move_to_the_member_record(tmp_path, monkeypatch):
    """A photo a member added to their login moves to their member record (where the
    front desk sees the same one); staff keep theirs. Downgrading moves it back."""
    import sqlalchemy as sa

    url = f"sqlite:///{(tmp_path / 'photos.db').as_posix()}"
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "alembic"))
    cfg.attributes["configure_logger"] = False
    from app.core import config as app_config
    monkeypatch.setattr(app_config.get_settings(), "database_url", url)
    command.upgrade(cfg, "e5b8c1f0a7d3")
    engine = sa.create_engine(url)
    with engine.begin() as c:
        c.execute(sa.text("INSERT INTO gyms (id, name, owner_name, email, mobile, status) VALUES ('g', 'G', 'O', 'g@example.com', '1', 'active')"))
        c.execute(sa.text("INSERT INTO roles (id, name) VALUES ('rm', 'member'), ('ro', 'gym_owner')"))
        c.execute(sa.text("INSERT INTO users (id, gym_id, role_id, name, email, password_hash, is_active, photo_id) "
                          "VALUES ('um', 'g', 'rm', 'M', 'm@example.com', '!', 1, 'pm'), ('uo', 'g', 'ro', 'O', 'o@example.com', '!', 1, 'po')"))
        c.execute(sa.text("INSERT INTO members (id, gym_id, user_id, name, mobile_number, join_date, status, qr_token) "
                          "VALUES ('m', 'g', 'um', 'M', '9', '2026-12-01', 'active', 'q'), ('o', 'g', 'uo', 'O', '8', '2026-12-01', 'active', 'r')"))
        c.execute(sa.text("INSERT INTO profile_photos (id, user_id, image, thumb) VALUES ('pm', 'um', x'01', x'02'), ('po', 'uo', x'03', x'04')"))
    command.upgrade(cfg, "head")
    with engine.begin() as c:
        assert c.execute(sa.text("SELECT id, user_id, member_id FROM profile_photos ORDER BY id")).all() == [("pm", None, "m"), ("po", "uo", None)]
        assert dict(c.execute(sa.text("SELECT id, photo_id FROM users")).all()) == {"um": None, "uo": "po"}
        assert dict(c.execute(sa.text("SELECT id, photo_id FROM members")).all()) == {"m": "pm", "o": None}
        with pytest.raises(sa.exc.IntegrityError):  # a photo belongs to a login or a record, never both or neither
            c.execute(sa.text("INSERT INTO profile_photos (id, user_id, member_id, image, thumb) VALUES ('x', 'uo', 'o', x'05', x'06')"))
    with engine.begin() as c:
        c.execute(sa.text("INSERT INTO members (id, gym_id, name, mobile_number, join_date, status, qr_token, photo_id) "
                          "VALUES ('n', 'g', 'N', '7', '2026-12-01', 'active', 's', 'pn')"))
        c.execute(sa.text("INSERT INTO profile_photos (id, member_id, image, thumb) VALUES ('pn', 'n', x'07', x'08')"))
    command.downgrade(cfg, "e5b8c1f0a7d3")
    with engine.connect() as c:
        # The member's photo is back on their login; a record without a login can't keep one.
        assert c.execute(sa.text("SELECT id, user_id FROM profile_photos ORDER BY id")).all() == [("pm", "um"), ("po", "uo")]
        assert dict(c.execute(sa.text("SELECT id, photo_id FROM users")).all()) == {"um": "pm", "uo": "po"}
    engine.dispose()


def test_one_members_visits_use_the_member_index(database):
    """Check-in and a member's own history look up one member's visits newest first; on a
    big gym, walking the gym-wide time index instead made every check-in slow."""
    import sqlalchemy as sa

    from app.core.database import engine
    if engine.dialect.name != "sqlite":
        return  # plan wording is SQLite's; PostgreSQL picks by statistics
    with engine.connect() as c:
        plan = " ".join(r[3] for r in c.execute(sa.text(
            "EXPLAIN QUERY PLAN SELECT * FROM attendance_records WHERE gym_id = 'g' AND member_id = 'm' ORDER BY check_in_time DESC LIMIT 10")))
        assert "ix_attendance_member_checkin" in plan
        plan = " ".join(r[3] for r in c.execute(sa.text(
            "EXPLAIN QUERY PLAN SELECT * FROM payments WHERE gym_id = 'g' AND member_id = 'm' ORDER BY payment_date DESC LIMIT 10")))
        assert "ix_payments_member_date" in plan


def test_old_sets_are_rescored_with_the_new_formula(tmp_path, monkeypatch):
    """Stored e1RMs move to the new formula, so old and new weeks sit on one scale (a
    graph would otherwise show a false drop). The downgrade puts Epley back."""
    import sqlalchemy as sa

    url = f"sqlite:///{(tmp_path / 'rescore.db').as_posix()}"
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "alembic"))
    cfg.attributes["configure_logger"] = False
    from app.core import config as app_config
    monkeypatch.setattr(app_config.get_settings(), "database_url", url)
    command.upgrade(cfg, "a3c9e7f1d2b4")
    engine = sa.create_engine(url)
    with engine.begin() as c:
        c.execute(sa.text("INSERT INTO gyms (id, name, owner_name, email, mobile, status) VALUES ('g', 'G', 'O', 'g@example.com', '1', 'active')"))
        c.execute(sa.text("INSERT INTO members (id, gym_id, name, mobile_number, join_date, status, qr_token) VALUES ('m', 'g', 'M', '9', '2026-12-01', 'active', 'q')"))
        c.execute(sa.text("INSERT INTO exercises (id, name, primary_muscle, equipment) VALUES ('sq', 'Squat', 'quads', 'barbell'), ('pu', 'Pull-up', 'back', 'bodyweight')"))
        # Saved with Epley: 100x5 = 116.67, 80x12 = 112.00, 100x1 = 100.00, pull-up at 75 kg body weight x6 = 90.00.
        c.execute(sa.text("INSERT INTO workout_sets (id, gym_id, member_id, exercise_id, performed_on, weight_kg, reps, e1rm_kg, load_kg) VALUES "
                          "('a', 'g', 'm', 'sq', '2026-12-01', 100, 5, 116.67, 100), ('b', 'g', 'm', 'sq', '2026-12-01', 80, 12, 112.00, 80), "
                          "('c', 'g', 'm', 'sq', '2026-12-01', 100, 1, 100.00, 100), ('d', 'g', 'm', 'pu', '2026-12-01', 0, 6, 90.00, 75)"))
    command.upgrade(cfg, "head")
    with engine.connect() as c:
        rows = {i: (float(e), left) for i, e, left in c.execute(sa.text("SELECT id, e1rm_kg, reps_left FROM workout_sets"))}
    # 100 x 2200/1920 = 114.58; 80 x 1.42 = 113.60; 1 rep is the load; 75 x 2196/1860 = 88.55 (from load_kg, not weight_kg)
    assert rows == {"a": (114.58, None), "b": (113.60, None), "c": (100.00, None), "d": (88.55, None)}
    command.downgrade(cfg, "a3c9e7f1d2b4")
    with engine.connect() as c:
        assert {i: float(e) for i, e in c.execute(sa.text("SELECT id, e1rm_kg FROM workout_sets"))} == {"a": 116.67, "b": 112.00, "c": 100.00, "d": 90.00}
        assert "reps_left" not in {col["name"] for col in sa.inspect(c).get_columns("workout_sets")}
    engine.dispose()


def test_private_exercises_and_their_downgrade(tmp_path, monkeypatch):
    """Members' own exercises: one gym-wide name rule becomes two partial unique indexes
    (the gym's list by gym, each member's own by member). The old rule can't hold two
    members' "Landmine Press", so the downgrade first adds part of the id to private names."""
    import sqlalchemy as sa

    url = f"sqlite:///{(tmp_path / 'own.db').as_posix()}"
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "alembic"))
    cfg.attributes["configure_logger"] = False
    from app.core import config as app_config
    monkeypatch.setattr(app_config.get_settings(), "database_url", url)
    command.upgrade(cfg, "b7d2f4a9c6e1")
    engine = sa.create_engine(url)
    add = "INSERT INTO exercises (id, gym_id, member_id, name, primary_muscle, equipment) VALUES (:id, 'g', :member, :name, 'shoulders', 'barbell')"
    with engine.begin() as c:
        c.execute(sa.text("INSERT INTO gyms (id, name, owner_name, email, mobile, status) VALUES ('g', 'G', 'O', 'g@example.com', '1', 'active')"))
        c.execute(sa.text("INSERT INTO members (id, gym_id, name, mobile_number, join_date, status, qr_token) VALUES "
                          "('m1', 'g', 'A', '9', '2026-12-01', 'active', 'q1'), ('m2', 'g', 'B', '8', '2026-12-01', 'active', 'q2')"))
        c.execute(sa.text("INSERT INTO exercises (id, gym_id, name, primary_muscle, equipment) VALUES ('gym-landmine', 'g', 'Landmine Press', 'shoulders', 'barbell')"))
    command.upgrade(cfg, "head")
    long_name = "L" * 120
    with engine.begin() as c:
        cols = {col["name"] for col in sa.inspect(c).get_columns("exercises")}
        assert "member_id" in cols
        assert "uq_exercises_gym_name" not in {u["name"] for u in sa.inspect(c).get_unique_constraints("exercises")}
        for row in ({"id": "11111111-aaaa", "member": "m1", "name": "Landmine Press"}, {"id": "22222222-bbbb", "member": "m2", "name": "Landmine Press"},
                    {"id": "33333333-cccc", "member": "m1", "name": long_name}):
            c.execute(sa.text(add), row)  # the gym's name, and each other's: allowed
    for row in ({"id": "dup-own", "member": "m1", "name": "Landmine Press"}, {"id": "dup-gym", "member": None, "name": "Landmine Press"}):
        with pytest.raises(sa.exc.IntegrityError), engine.begin() as c:
            c.execute(sa.text(add), row)

    command.downgrade(cfg, "b7d2f4a9c6e1")
    with engine.begin() as c:
        names = dict(c.execute(sa.text("SELECT id, name FROM exercises")).all())
        assert names == {"gym-landmine": "Landmine Press", "11111111-aaaa": "Landmine Press (11111111)", "22222222-bbbb": "Landmine Press (22222222)",
                         "33333333-cccc": "L" * 109 + " (33333333)"}
        assert all(len(n) <= 120 for n in names.values())
        assert "member_id" not in {col["name"] for col in sa.inspect(c).get_columns("exercises")}
        assert "uq_exercises_gym_name" in {u["name"] for u in sa.inspect(c).get_unique_constraints("exercises")}
    with pytest.raises(sa.exc.IntegrityError), engine.begin() as c:
        c.execute(sa.text("INSERT INTO exercises (id, gym_id, name, primary_muscle, equipment) VALUES ('again', 'g', 'Landmine Press', 'shoulders', 'barbell')"))
    engine.dispose()
