"""Audit trail: who changed what, in which gym.

record() adds the row to the caller's session; it is saved by the caller's
commit, so the change and its audit row succeed or fail together.
"""

from sqlalchemy.orm import Session

from app import models


def record(db: Session, gym_id: str | None, actor: models.User | None, action: str, entity_type: str, entity_id: str | None = None, detail: str | None = None) -> None:
    db.add(models.AuditLog(
        gym_id=gym_id,
        actor_user_id=actor.id if actor else None,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        detail=(detail or None) and detail[:255],
    ))
