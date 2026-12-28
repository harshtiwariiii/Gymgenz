from typing import Any, Generic, TypeVar

from sqlalchemy import select
from sqlalchemy.orm import Session

ModelT = TypeVar("ModelT")

MAX_PAGE = 200


class BaseRepository(Generic[ModelT]):
    def __init__(self, db: Session, model: type[ModelT]):
        self.db = db
        self.model = model

    def get(self, id: str) -> ModelT | None:
        return self.db.get(self.model, id)

    def list(self, gym_id: str | None = None, limit: int = 50, offset: int = 0, order_by=None, filters: list | None = None,
             options: tuple = ()) -> list[ModelT]:
        stmt = select(self.model).options(*options)
        if gym_id is not None and hasattr(self.model, "gym_id"):
            stmt = stmt.where(self.model.gym_id == gym_id)
        for condition in filters or []:
            stmt = stmt.where(condition)
        if order_by is not None:
            stmt = stmt.order_by(*order_by) if isinstance(order_by, (list, tuple)) else stmt.order_by(order_by)
        elif hasattr(self.model, "created_at"):
            stmt = stmt.order_by(self.model.created_at.desc())
        stmt = stmt.limit(min(limit, MAX_PAGE)).offset(offset)
        return list(self.db.scalars(stmt).unique().all())

    def create(self, data: dict[str, Any]) -> ModelT:
        obj = self.model(**data)
        self.db.add(obj)
        self.db.commit()
        self.db.refresh(obj)
        return obj

    def update(self, obj: ModelT, data: dict[str, Any]) -> ModelT:
        """Apply every key that was sent, including None, so clients can clear a field (B7)."""
        for key, value in data.items():
            setattr(obj, key, value)
        self.db.commit()
        self.db.refresh(obj)
        return obj

    def delete(self, obj: ModelT) -> None:
        self.db.delete(obj)
        self.db.commit()
