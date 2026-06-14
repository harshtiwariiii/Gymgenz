from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app import models
from app.repositories.domain import MemberRepository


class MemberService:
    def __init__(self, db: Session):
        self.repo = MemberRepository(db)

    def list(self, gym_id: str, q: str | None = None) -> list[models.Member]:
        return self.repo.search(gym_id, q)

    def create(self, gym_id: str, data: dict) -> models.Member:
        return self.repo.create({**data, "gym_id": gym_id})

    def update(self, gym_id: str, member_id: str, data: dict) -> models.Member:
        member = self.repo.get(member_id)
        if not member or member.gym_id != gym_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Member not found")
        return self.repo.update(member, data)

    def delete(self, gym_id: str, member_id: str) -> None:
        member = self.repo.get(member_id)
        if not member or member.gym_id != gym_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Member not found")
        self.repo.delete(member)
