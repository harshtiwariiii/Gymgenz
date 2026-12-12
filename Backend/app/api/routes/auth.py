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
from app.schemas import LoginRequest, RefreshRequest, Token, UserOut
from app.services.auth_service import AuthService

router = APIRouter()
settings = get_settings()
REFRESH_PATH = f"{settings.api_prefix}/auth"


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
    client_ip = request.client.host if request.client else "unknown"
    return _respond(request, response, AuthService(db).login(payload.email, payload.password, client_ip))


@router.post("/refresh", response_model=Token, response_model_exclude_none=True)
def refresh(request: Request, response: Response, payload: RefreshRequest | None = None, db: Session = Depends(get_db)):
    token = payload.refresh_token if payload and payload.refresh_token else request.cookies.get(REFRESH_COOKIE)
    return _respond(request, response, AuthService(db).refresh(token))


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
