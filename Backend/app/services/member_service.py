from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app import models
from app.core.saas import TIERS
from app.repositories.domain import MemberRepository


class MemberService:
    def __init__(self, db: Session):
        self.repo = MemberRepository(db)

    def list(self, gym_id: str, q: str | None = None, status_filter: str | None = None, limit: int = 50, offset: int = 0) -> list[models.Member]:
        return self.repo.search(gym_id, q, status_filter, limit, offset)

    def create(self, gym: models.Gym, data: dict) -> models.Member:
        tier = TIERS.get(gym.subscription_tier, TIERS["free"])
        if tier.member_limit is not None and self.repo.count(gym.id) >= tier.member_limit:
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail=f"The {tier.name} plan allows {tier.member_limit} members. Upgrade to add more.",
            )
        return self.repo.create({**data, "gym_id": gym.id})

    def _get(self, gym_id: str, member_id: str) -> models.Member:
        member = self.repo.get(member_id)
        if not member or member.gym_id != gym_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Member not found")
        return member

    def get(self, gym_id: str, member_id: str) -> models.Member:
        return self._get(gym_id, member_id)

    def update(self, gym_id: str, member_id: str, data: dict) -> models.Member:
        return self.repo.update(self._get(gym_id, member_id), data)

    def archive(self, gym_id: str, member_id: str) -> None:
        """Soft delete: history (payments, attendance) keeps its foreign keys."""
        member = self._get(gym_id, member_id)
        self.repo.update(member, {"status": "archived"})
