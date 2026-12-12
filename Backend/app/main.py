import logging
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app import models  # noqa: F401  (registers tables on Base.metadata)
from app.api.router import api_router
from app.core.config import get_settings

settings = get_settings()
settings.validate()
logger = logging.getLogger("gymflow.request")
logging.basicConfig(level=logging.INFO, format="%(message)s")

# The schema is owned by Alembic (B10): run `alembic upgrade head` before starting.
app = FastAPI(title=settings.app_name, version="0.2.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_log(request: Request, call_next):
    """One structured log line per request, with a request id the client can quote."""
    request_id = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
    start = time.perf_counter()
    response = await call_next(request)
    response.headers["x-request-id"] = request_id
    logger.info('{"request_id":"%s","method":"%s","path":"%s","status":%d,"ms":%.1f}',
                request_id, request.method, request.url.path, response.status_code, (time.perf_counter() - start) * 1000)
    return response


app.include_router(api_router, prefix=settings.api_prefix)


@app.get("/health")
def health():
    return {"status": "ok", "service": "gymflow-api", "env": settings.app_env}
