from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app import models
from app.api.deps import require_roles, tenant_gym_id
from app.core.database import get_db
from app.repositories.base import BaseRepository
from app.schemas import PaymentCreate, PaymentOut


router = APIRouter()
invoice_router = APIRouter()
staff = require_roles("gym_owner", "receptionist", "super_admin")


@router.get("", response_model=list[PaymentOut])
def list_payments(db: Session = Depends(get_db), user=Depends(staff)):
    return BaseRepository(db, models.Payment).list(tenant_gym_id(user), limit=200)


@router.get("/history", response_model=list[PaymentOut])
def history(member_id: str | None = None, db: Session = Depends(get_db), user=Depends(staff)):
    rows = BaseRepository(db, models.Payment).list(tenant_gym_id(user), limit=500)
    return [row for row in rows if not member_id or row.member_id == member_id]


@router.post("", response_model=PaymentOut, status_code=status.HTTP_201_CREATED)
def create_payment(payload: PaymentCreate, db: Session = Depends(get_db), user=Depends(staff)):
    gym_id = tenant_gym_id(user)
    member = db.get(models.Member, payload.member_id)
    if not member or member.gym_id != gym_id:
        raise HTTPException(status_code=404, detail="Member not found")
    return BaseRepository(db, models.Payment).create({**payload.dict(), "gym_id": gym_id})


@invoice_router.get("")
def list_invoices(db: Session = Depends(get_db), user=Depends(staff)):
    return BaseRepository(db, models.Invoice).list(tenant_gym_id(user), limit=200)
