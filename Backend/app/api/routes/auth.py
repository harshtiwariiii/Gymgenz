"""Login, refresh and logout.

Two modes:
* Browser (the GymFlow web app) sends X-Requested-With. Tokens go into httpOnly
  cookies that page scripts can't read, and the JSON body carries no tokens.
* API clients (scripts, a future mobile app) get the tokens in the JSON body and
  send them as a Bearer header.
"""

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import ACCESS_COOKIE, CSRF_HEADER, REFRESH_COOKIE, get_current_user
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import LoginRateLimiter
from app.schemas import GymSignup, LoginRequest, PasswordChange, PasswordForgot, PasswordReset, RefreshRequest, SessionOut, Token, UserOut
from app.services import audit
from app.services.auth_service import AuthService
from app.services.gym_service import create_gym

router = APIRouter()
settings = get_settings()
REFRESH_PATH = f"{settings.api_prefix}/auth"
# Sign-ups per IP per hour; the counts share the login limiter's table.
signup_limiter = LoginRateLimiter(settings.signups_per_ip_per_hour, 3600)


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _agent(request: Request) -> str | None:
    return request.headers.get("user-agent")


def _browser(request: Request) -> bool:
    return bool(request.headers.get(CSRF_HEADER))


def _set_cookies(response: Response, tokens: dict) -> None:
    common = {"httponly": True, "secure": settings.cookie_secure, "samesite": "lax", "domain": settings.cookie_domain}
    response.set_cookie(ACCESS_COOKIE, tokens["access_token"], max_age=settings.access_token_expire_minutes * 60, path="/", **common)
    response.set_cookie(REFRESH_COOKIE, tokens["refresh_token"], max_age=settings.refresh_token_expire_days * 86400, path=REFRESH_PATH, **common)


def _clear_cookies(response: Response) -> None:
    response.delete_cookie(ACCESS_COOKIE, path="/", domain=settings.cookie_domain)
    response.delete_cookie(REFRESH_COOKIE, path=REFRESH_PATH, domain=settings.cookie_domain)


def _respond(request: Request, response: Response, tokens: dict) -> Token:
    if _browser(request):
        _set_cookies(response, tokens)
        return Token(token_type="cookie")
    return Token(**tokens)


@router.post("/login", response_model=Token, response_model_exclude_none=True)
def login(payload: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    return _respond(request, response, AuthService(db).login(payload.email, payload.password, _client_ip(request), _agent(request)))


@router.post("/signup", response_model=Token, response_model_exclude_none=True, status_code=status.HTTP_201_CREATED)
def signup(payload: GymSignup, request: Request, response: Response, db: Session = Depends(get_db)):
    """A gym owner creates their gym and owner login from the website, and is signed in.

    Limited per IP; a filled hidden `website` field marks a bot, which gets a normal
    looking answer and no account. The gym starts on Starter (or, while pricing is
    off, the pilot with every feature) with four example membership plans.
    """
    if not get_settings().self_signup_enabled:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Sign-up is closed. Book a demo and we will set up your gym.")
    key = f"signup:{_client_ip(request)}"
    if signup_limiter.is_blocked(db, key):
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Too many sign-ups from this network. Try again in an hour, or book a demo.")
    signup_limiter.record_failure(db, key)  # counts every attempt
    if payload.website:
        return Token(token_type="cookie")
    gym, owner = create_gym(
        db,
        gym_fields={"name": payload.gym_name, "owner_name": payload.owner_name, "email": payload.email, "mobile": payload.mobile,
                    "city": payload.city, "language": payload.language, "timezone": settings.default_timezone, "subscription_tier": "free"},
        owner_name=payload.owner_name,
        owner_email=payload.email,
        owner_password=payload.password,
    )
    audit.record(db, gym.id, owner, "gym.signup", "gym", gym.id, f"{gym.name}, {gym.city}: signed up on the website and accepted the terms")
    db.commit()
    return _respond(request, response, AuthService(db).start_session(owner, _agent(request)))


@router.post("/refresh", response_model=Token, response_model_exclude_none=True)
def refresh(request: Request, response: Response, payload: RefreshRequest | None = None, db: Session = Depends(get_db)):
    token = payload.refresh_token if payload and payload.refresh_token else request.cookies.get(REFRESH_COOKIE)
    return _respond(request, response, AuthService(db).refresh(token, _agent(request)))


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, payload: RefreshRequest | None = None, db: Session = Depends(get_db)):
    """Ends every session of the user (all devices) and clears the browser cookies.

    Works with an expired access token too: the refresh token identifies the user.
    """
    service = AuthService(db)
    token = payload.refresh_token if payload and payload.refresh_token else request.cookies.get(REFRESH_COOKIE)
    try:
        service.revoke(service.user_from_refresh(token))
    except HTTPException:  # already signed out or token expired: still clear the cookies
        pass
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    _clear_cookies(response)
    return response


@router.get("/me", response_model=UserOut)
def me(current_user=Depends(get_current_user)):
    return current_user


@router.post("/change-password", response_model=Token, response_model_exclude_none=True)
def change_password(payload: PasswordChange, request: Request, response: Response, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    """Signs out every other device; this one gets fresh tokens."""
    return _respond(request, response, AuthService(db).change_password(current_user, payload.current_password, payload.new_password, _agent(request)))


@router.post("/forgot-password", status_code=status.HTTP_202_ACCEPTED)
def forgot_password(payload: PasswordForgot, request: Request, db: Session = Depends(get_db)):
    """Emails a one-time reset link if the account exists. The answer is the same
    either way, so this can't be used to find out who has an account."""
    AuthService(db).request_reset(payload.email, _client_ip(request))
    return {"detail": "If that email has a GymFlow account, a reset link is on its way."}


@router.post("/reset-password", status_code=status.HTTP_204_NO_CONTENT)
def reset_password(payload: PasswordReset, db: Session = Depends(get_db)):
    AuthService(db).reset_password(payload.token, payload.new_password)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# Signed-in devices ---------------------------------------------------------------

@router.get("/sessions", response_model=list[SessionOut])
def sessions(request: Request, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    """Every phone and computer signed in to this account, most recently active first."""
    return AuthService(db).sessions(current_user, getattr(request.state, "session_id", None))


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def end_session(session_id: str, request: Request, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    """Sign out one device. Ending this device's own session also clears its cookies."""
    AuthService(db).end_session(current_user, session_id)
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    if session_id == getattr(request.state, "session_id", None):
        _clear_cookies(response)
    return response


@router.post("/sessions/end-others", response_model=Token, response_model_exclude_none=True)
def end_other_sessions(request: Request, response: Response, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    """Sign out every other device; this one gets fresh tokens."""
    return _respond(request, response, AuthService(db).end_other_sessions(current_user, _agent(request)))
