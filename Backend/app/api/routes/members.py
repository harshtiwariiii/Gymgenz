import json
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request, Response, status
from fastapi.responses import Response as RawResponse
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.api.deps import FRONT_DESK_ROLES, STAFF_ROLES, Scope, scope_for
from app.core.database import get_db
from app.schemas import ImportRequest, ImportResult, MemberCreate, MemberLoginCreate, MemberLoginUpdate, MemberOut, MemberUpdate
from app.services import photos
from app.services.import_service import ImportService
from app.services.member_service import MemberService
from app.services.qr import qr_svg

router = APIRouter()


@router.get("", response_model=list[MemberOut])
def list_members(
    q: str | None = None,
    status_filter: Literal["active", "inactive", "archived"] | None = Query(None, alias="status"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    scope: Scope = Depends(scope_for(*STAFF_ROLES)),
):
    return MemberService(db).list(scope.gym_id, q, status_filter, limit, offset)


@router.post("", response_model=MemberOut, status_code=status.HTTP_201_CREATED)
def create_member(payload: MemberCreate, db: Session = Depends(get_db), scope: Scope = Depends(scope_for(*FRONT_DESK_ROLES))):
    return MemberService(db).create(scope.gym, payload.model_dump(), scope.user)


@router.post("/import", response_model=ImportResult)
def import_members(payload: ImportRequest, db: Session = Depends(get_db), scope: Scope = Depends(scope_for("gym_owner"))):
    """Bring members over from Excel or another app. dry_run checks every row and saves nothing."""
    return ImportService(db).run(scope.gym, payload.model_dump(), scope.user)


@router.get("/{member_id}", response_model=MemberOut)
def get_member(member_id: str, db: Session = Depends(get_db), scope: Scope = Depends(scope_for(*STAFF_ROLES))):
    return MemberService(db).get(scope.gym_id, member_id)


@router.get("/{member_id}/qr.svg")
def member_qr(member_id: str, db: Session = Depends(get_db), scope: Scope = Depends(scope_for(*STAFF_ROLES))):
    """Printable QR card for the member's check-in token."""
    member = MemberService(db).get(scope.gym_id, member_id)
    return RawResponse(content=qr_svg(member.qr_token, scale=6), media_type="image/svg+xml")


@router.post("/{member_id}/qr/rotate", response_model=MemberOut)
def rotate_qr(member_id: str, db: Session = Depends(get_db), scope: Scope = Depends(scope_for(*FRONT_DESK_ROLES))):
    """Issue a new QR card (lost card, or a shared screenshot). The old code stops working."""
    return MemberService(db).rotate_qr(scope.gym_id, member_id, scope.user)


@router.put("/{member_id}", response_model=MemberOut)
@router.patch("/{member_id}", response_model=MemberOut)
def update_member(member_id: str, payload: MemberUpdate, db: Session = Depends(get_db), scope: Scope = Depends(scope_for(*FRONT_DESK_ROLES))):
    return MemberService(db).update(scope.gym_id, member_id, payload.model_dump(exclude_unset=True), scope.user)


@router.delete("/{member_id}", status_code=status.HTTP_204_NO_CONTENT)
def archive_member(member_id: str, db: Session = Depends(get_db), scope: Scope = Depends(scope_for(*FRONT_DESK_ROLES))):
    MemberService(db).archive(scope.gym_id, member_id, scope.user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{member_id}/login", response_model=MemberOut, status_code=status.HTTP_201_CREATED)
def create_member_login(member_id: str, payload: MemberLoginCreate, db: Session = Depends(get_db), scope: Scope = Depends(scope_for(*FRONT_DESK_ROLES))):
    """Give a member their own login: card, membership, calorie and strength tracker."""
    return MemberService(db).create_login(scope.gym_id, member_id, payload.email, payload.password, scope.user)


@router.patch("/{member_id}/login", response_model=MemberOut)
def update_member_login(member_id: str, payload: MemberLoginUpdate, db: Session = Depends(get_db), scope: Scope = Depends(scope_for(*FRONT_DESK_ROLES))):
    """Reset the password or switch the login off/on. Either signs the member out everywhere."""
    return MemberService(db).update_login(scope.gym_id, member_id, payload.password, payload.is_active, scope.user)


@router.get("/{member_id}/export")
def export_member(member_id: str, db: Session = Depends(get_db), scope: Scope = Depends(scope_for("gym_owner"))):
    """All data held about the member, as a JSON download (DPDP Act right to access)."""
    data = MemberService(db).export(scope.gym_id, member_id)
    return Response(
        content=json.dumps(data, ensure_ascii=False, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": f"attachment; filename=member-{member_id}.json"},
    )


@router.post("/{member_id}/erase", response_model=MemberOut)
def erase_member(member_id: str, db: Session = Depends(get_db), scope: Scope = Depends(scope_for("gym_owner"))):
    """Owner only, can't be undone: removes personal data, logs and the login. Invoices
    and payments keep amounts and dates only (accounts must be kept for tax)."""
    return MemberService(db).erase(scope.gym_id, member_id, scope.user)


@router.get("/{member_id}/photo")
def member_photo(member_id: str, size: Literal["full", "thumb"] = "thumb", db: Session = Depends(get_db), scope: Scope = Depends(scope_for(*STAFF_ROLES))):
    """The member's photo, so the desk can match a face to a card."""
    member = MemberService(db).get(scope.gym_id, member_id)
    return RawResponse(content=photos.photo_bytes(db, photos.holder_for_member(member), size), media_type="image/webp",
                       headers={"Cache-Control": "private, max-age=86400"})


@router.put("/{member_id}/photo", response_model=MemberOut)
async def upload_member_photo(member_id: str, request: Request, db: Session = Depends(get_db), scope: Scope = Depends(scope_for(*FRONT_DESK_ROLES))):
    """The front desk adds a member's photo, with the member's OK. It's the same photo the
    member sees on My account, where they can change or remove it."""
    service = MemberService(db)
    await run_in_threadpool(service.photo_member, scope.gym_id, member_id)  # 404 or 409 before the upload is read
    raw = await photos.read_upload(request)
    return await run_in_threadpool(service.set_photo, scope.gym_id, member_id, raw, scope.user)


@router.delete("/{member_id}/photo", response_model=MemberOut)
def delete_member_photo(member_id: str, db: Session = Depends(get_db), scope: Scope = Depends(scope_for(*FRONT_DESK_ROLES))):
    return MemberService(db).remove_photo(scope.gym_id, member_id, scope.user)
