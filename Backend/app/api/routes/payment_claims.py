"""UPI payments members send from their app, and the desk's list to confirm them."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import FRONT_DESK_ROLES, Scope, resolve_member, scope_for
from app.core.database import get_db
from app.schemas import ClaimConfirmed, ClaimCreate, ClaimOut, ClaimReject, DeskClaim, MyBilling, PayLink, PayTarget
from app.services.claim_service import ClaimService

my_router = APIRouter()
router = APIRouter()
member_scope = scope_for("member")
desk_scope = scope_for(*FRONT_DESK_ROLES)


@my_router.get("/billing", response_model=MyBilling)
def my_billing(db: Session = Depends(get_db), scope: Scope = Depends(member_scope)):
    """What I owe, the plans I can buy, and the payments I sent."""
    return ClaimService(db).billing(scope.gym, resolve_member(db, scope, None))


@my_router.post("/pay-link", response_model=PayLink)
def my_pay_link(payload: PayTarget, db: Session = Depends(get_db), scope: Scope = Depends(member_scope)):
    """The UPI link and QR for one bill or plan. Saves nothing."""
    return ClaimService(db).pay_link(scope.gym, resolve_member(db, scope, None), payload.model_dump())


@my_router.post("/payment-claims", response_model=ClaimOut, status_code=status.HTTP_201_CREATED)
def send_payment(payload: ClaimCreate, db: Session = Depends(get_db), scope: Scope = Depends(member_scope)):
    """I paid: here is the reference. The desk checks it before it counts."""
    return ClaimService(db).send(scope.gym, resolve_member(db, scope, None), payload.model_dump())


@router.get("", response_model=list[DeskClaim])
def waiting(db: Session = Depends(get_db), scope: Scope = Depends(desk_scope)):
    return ClaimService(db).waiting(scope.gym_id)


@router.post("/{claim_id}/confirm", response_model=ClaimConfirmed)
def confirm(claim_id: str, db: Session = Depends(get_db), scope: Scope = Depends(desk_scope)):
    return ClaimService(db).confirm(scope.gym, claim_id, scope.user)


@router.post("/{claim_id}/reject", response_model=DeskClaim)
def reject(claim_id: str, payload: ClaimReject, db: Session = Depends(get_db), scope: Scope = Depends(desk_scope)):
    return ClaimService(db).reject(scope.gym_id, claim_id, payload.reason, scope.user)
