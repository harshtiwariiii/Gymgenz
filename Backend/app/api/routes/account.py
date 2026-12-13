"""My account, for every login: photo, language, contact details, training profile,
suggested calorie and protein targets, and "I train here too" for gym staff.

Signed-in devices live under /auth/sessions; the password under /auth/change-password.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import Response
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app import models
from app.api.deps import STAFF_ROLES, get_current_user, own_member
from app.core.database import get_db
from app.core.timeutils import gym_today
from app.schemas import AccountOut, AccountUpdate, TrainHereRequest
from app.services import photos
from app.services.body_service import BodyService
from app.services.member_service import MemberService
from app.services.targets import suggest

router = APIRouter()
PHOTO_CACHE = "private, max-age=86400"  # the URL carries the photo id, so a new photo is a new URL


def account_out(db: Session, user: models.User) -> dict:
    gym = user.gym if user.gym_id else None
    member = own_member(db, user, user.gym_id)
    suggested = None
    if member is not None and gym is not None:
        today = gym_today(gym.timezone)
        weight = BodyService(db).timeline(member).on(today)
        suggested = suggest(weight, member.height_cm, member.birth_year, member.sex, member.training_days_per_week, member.weight_goal, today)
    return {
        "user": user,
        "member": member,
        "can_train_here": gym is not None and user.role.name in STAFF_ROLES and member is None,
        "suggested": suggested,
    }


def _active_gym(user: models.User) -> models.Gym:
    if not user.gym_id or user.gym is None or user.gym.status != "active":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This needs a login of an active gym")
    return user.gym


@router.get("", response_model=AccountOut)
def get_account(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    return account_out(db, user)


@router.patch("", response_model=AccountOut)
def update_account(payload: AccountUpdate, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    data = payload.model_dump(exclude_unset=True)
    if "language" in data:
        user.language = data.pop("language")
        db.commit()
    if data:
        gym = _active_gym(user)
        member = own_member(db, user, gym.id)
        if member is None:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Start tracking your own training first (Train here too), then these can be saved.")
        MemberService(db).update_self(gym, member, data, user)
    db.refresh(user)
    return account_out(db, user)


# Photo ------------------------------------------------------------------------------

@router.put("/photo", response_model=AccountOut)
async def upload_photo(request: Request, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    """The photo is the request body (image/jpeg, image/png or image/webp), read with a
    cap so an oversized upload is cut off early instead of being stored first."""
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > photos.MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="That photo is over 8 MB. Pick a smaller one.")
    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body) > photos.MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="That photo is over 8 MB. Pick a smaller one.")

    def save() -> dict:
        photos.set_photo(db, user, bytes(body))
        db.refresh(user)
        return account_out(db, user)

    return await run_in_threadpool(save)  # decoding a big photo shouldn't hold up other requests


@router.delete("/photo", response_model=AccountOut)
def delete_photo(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    photos.remove_photo(db, user)
    db.refresh(user)
    return account_out(db, user)


@router.get("/photo")
def my_photo(size: str = Query("full", pattern="^(full|thumb)$"), db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    return Response(content=photos.photo_bytes(db, user, size), media_type="image/webp", headers={"Cache-Control": PHOTO_CACHE})


# I train here too ---------------------------------------------------------------------

@router.post("/member", response_model=AccountOut)
def train_here(payload: TrainHereRequest, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    """Gym staff start tracking their own strength, body weight and food here."""
    MemberService(db).train_here(_active_gym(user), user, payload.member_id, payload.mobile_number)
    db.refresh(user)
    return account_out(db, user)


@router.delete("/member", response_model=AccountOut)
def stop_training_here(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    """Staff only: the member record and its history stay, without the login."""
    MemberService(db).stop_training_here(_active_gym(user), user)
    db.refresh(user)
    return account_out(db, user)
