import json
import logging
import re
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DataError

from app import models  # noqa: F401  (registers tables on Base.metadata)
from app.api.router import api_router
from app.core.config import get_settings

settings = get_settings()
settings.validate()
logger = logging.getLogger("gymflow.request")
logging.basicConfig(level=logging.INFO, format="%(message)s")

# A client may send its own request id (to quote in support chats). Anything that
# isn't a short plain token is replaced, so it can't forge or break log lines.
REQUEST_ID = re.compile(r"[A-Za-z0-9._-]{1,64}")

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Resource-Policy": "same-site",
    # The API only returns JSON, SVG and CSV: nothing in a response may run scripts.
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
}

# The schema is owned by Alembic (B10): run `alembic upgrade head` before starting.
app = FastAPI(title=settings.app_name, version=settings.api_version)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_log(request: Request, call_next):
    """One JSON log line per request, with a request id the client can quote."""
    sent = request.headers.get("x-request-id", "")
    request_id = sent if REQUEST_ID.fullmatch(sent) else uuid.uuid4().hex[:12]
    start = time.perf_counter()
    response = await call_next(request)
    response.headers["x-request-id"] = request_id
    for name, value in SECURITY_HEADERS.items():
        response.headers.setdefault(name, value)
    if settings.cookie_secure:
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    if request.url.path.startswith(f"{settings.api_prefix}/auth"):
        response.headers["Cache-Control"] = "no-store"
    logger.info(json.dumps({
        "request_id": request_id, "method": request.method, "path": request.url.path,
        "status": response.status_code, "ms": round((time.perf_counter() - start) * 1000, 1),
    }))
    return response


@app.exception_handler(ValueError)
async def zero_byte(_: Request, error: ValueError):
    """PostgreSQL text can't hold a zero byte, and the driver refuses it with a bare
    ValueError. Only a broken or hostile client sends one: that is a 422, not a crash."""
    if "NUL (0x00)" in str(error):
        return JSONResponse(status_code=422, content={"detail": "The text has a character that can't be saved"})
    raise error


@app.exception_handler(DataError)
async def does_not_fit(_: Request, error: DataError):
    """A value PostgreSQL can't store (too long, out of range) that a schema let through."""
    logger.warning("value refused by the database: %s", type(error.orig).__name__)
    return JSONResponse(status_code=422, content={"detail": "One of the values is too long or out of range"})


app.include_router(api_router, prefix=settings.api_prefix)


@app.get("/health")
def health():
    return {"status": "ok", "service": "gymflow-api", "version": settings.api_version}
