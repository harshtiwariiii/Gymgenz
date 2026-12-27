"""Row locks for check-then-write steps (plan limits, settling a due).

On PostgreSQL SELECT ... FOR UPDATE makes a second request wait until the first
commits, so two people can't both pass a limit or both collect the same due.
SQLite has no row locks; there a write already locks the whole database.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models


def lock_gym(db: Session, gym_id: str) -> None:
    db.flush()
    db.execute(select(models.Gym.id).where(models.Gym.id == gym_id).with_for_update())


def lock_row(db: Session, model, row_id: str):
    """Lock the row and re-read it, so the values used are the ones after any other
    request's commit (populate_existing replaces what this session had cached).
    Pending changes are flushed first, so the re-read can't throw them away."""
    db.flush()
    stmt = select(model).where(model.id == row_id).with_for_update().execution_options(populate_existing=True)
    return db.scalar(stmt)
