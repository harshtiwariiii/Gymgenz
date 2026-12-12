"""Fails if a model changed without a new Alembic migration (B10)."""

from alembic import command
from alembic.config import Config

from tests.conftest import BACKEND


def test_models_match_migrations(database):
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "alembic"))
    cfg.attributes["configure_logger"] = False
    command.check(cfg)  # raises if autogenerate would produce any operation
