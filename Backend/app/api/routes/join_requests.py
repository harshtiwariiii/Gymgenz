"""The gym's joining form: the public page behind the poster, and the desk's list."""

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import FRONT_DESK_ROLES, Scope, scope_for
from app.core.database import get_db
from app.core.security import LoginRateLimiter
from app.schemas import JoinApprove, JoinApproved, JoinForm, JoinRequestOut, JoinSettings, JoinSettingsUpdate, JoinSubmit
from app.services.join_service import JoinService
from app.services.qr import qr_svg

router = APIRouter()
public_router = APIRouter()
desk_scope = scope_for(*FRONT_DESK_ROLES)

# People joining stand at the desk on the gym's one Wi-Fi address, so this is generous.
FORMS_PER_IP_PER_HOUR = 30
limiter = LoginRateLimiter(FORMS_PER_IP_PER_HOUR, 3600)
THANKS = {"detail": "Your form reached the gym. Please go to the desk."}


@public_router.get("/{code}", response_model=JoinForm)
def join_form(code: str, db: Session = Depends(get_db)):
    service = JoinService(db)
    return service.form(service.open_gym(code))


@public_router.post("/{code}", status_code=status.HTTP_201_CREATED)
def submit_form(code: str, payload: JoinSubmit, request: Request, db: Session = Depends(get_db)):
    service = JoinService(db)
    gym = service.open_gym(code)
    key = f"join:{request.client.host if request.client else 'unknown'}"
    if limiter.is_blocked(db, key):
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Too many forms from this network. Please ask at the desk.")
    limiter.record_failure(db, key)  # counts every form
    if not payload.website:  # a filled hidden field marks a bot: a normal answer, nothing saved
        service.submit(gym, payload.model_dump(exclude={"website", "accept_privacy"}))
    return THANKS


@router.get("", response_model=list[JoinRequestOut])
def waiting(db: Session = Depends(get_db), scope: Scope = Depends(desk_scope)):
    return JoinService(db).list(scope.gym_id)


@router.get("/form", response_model=JoinSettings)
def form_settings(db: Session = Depends(get_db), scope: Scope = Depends(desk_scope)):
    return JoinService(db).settings(scope.gym)


@router.patch("/form", response_model=JoinSettings)
def switch_form(payload: JoinSettingsUpdate, db: Session = Depends(get_db), scope: Scope = Depends(scope_for("gym_owner"))):
    return JoinService(db).switch(scope.gym, payload.enabled, scope.user)


@router.post("/form/new-code", response_model=JoinSettings)
def new_code(db: Session = Depends(get_db), scope: Scope = Depends(scope_for("gym_owner"))):
    """Posters with the old code stop working."""
    return JoinService(db).new_code(scope.gym, scope.user)


@router.get("/form/qr.svg")
def form_qr(db: Session = Depends(get_db), scope: Scope = Depends(desk_scope)):
    url = JoinService(db).url(scope.gym)
    if not url:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Switch the joining form on first")
    return Response(content=qr_svg(url, scale=10), media_type="image/svg+xml")


@router.post("/{request_id}/approve", response_model=JoinApproved)
def approve(request_id: str, payload: JoinApprove, db: Session = Depends(get_db), scope: Scope = Depends(desk_scope)):
    return JoinService(db).approve(scope.gym, request_id, payload.model_dump(), scope.user)


@router.post("/{request_id}/reject", status_code=status.HTTP_204_NO_CONTENT)
def reject(request_id: str, db: Session = Depends(get_db), scope: Scope = Depends(desk_scope)):
    JoinService(db).reject(scope.gym_id, request_id, scope.user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
