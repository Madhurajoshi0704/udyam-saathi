"""UdyamSaathi API entry point.  Run: uvicorn app.main:app --reload"""
import logging
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import APIRouter, FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.db.session import tx
from app.core.errors import ApiError, api_error_handler, validation_error_handler
from app.routers import ask, auth, costing, documents, interview, network, profile, reviewer, sell, voice

# First-start setup (AUTO_SETUP=true on hosted deploys). It runs at startup and, in
# case the host skips startup events, again before the first request until it
# succeeds. A failure is logged and shown on /api/v1/health instead of hanging.
_setup = {"done": False, "error": None}
_setup_lock = threading.Lock()


def ensure_setup() -> None:
    if _setup["done"] or not get_settings().auto_setup:
        return
    with _setup_lock:
        if _setup["done"]:
            return
        from app import bootstrap

        try:
            bootstrap.run()
            _setup.update(done=True, error=None)
        except Exception as e:  # keep serving; health shows the reason
            logging.getLogger("udyamsaathi.bootstrap").exception("setup failed")
            _setup["error"] = f"{type(e).__name__}: {e}"[:500]


@asynccontextmanager
async def lifespan(_: FastAPI):
    await run_in_threadpool(ensure_setup)
    yield


app = FastAPI(title="UdyamSaathi API", version="0.1.0", lifespan=lifespan)
app.add_exception_handler(ApiError, api_error_handler)
app.add_exception_handler(RequestValidationError, validation_error_handler)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in get_settings().cors_origins.split(",")],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.middleware("http")
async def setup_before_first_request(request: Request, call_next):
    if not _setup["done"] and get_settings().auto_setup:
        await run_in_threadpool(ensure_setup)
    return await call_next(request)


api = APIRouter(prefix="/api/v1")
for r in (auth.router, auth.me_router, voice.router, profile.router, ask.router, costing.router, reviewer.router,
          sell.router, sell.public, documents.router, network.router, interview.router):
    api.include_router(r)


@api.get("/health", tags=["health"])
def health():
    s = get_settings()
    setup = "off" if not s.auto_setup else "ok" if _setup["done"] else _setup["error"] or "pending"
    # One tiny query, so the web app's warm-up also wakes the database after it slept.
    try:
        with tx() as conn:
            conn.execute("SELECT 1")
        db = "ok"
    except Exception:
        db = "unreachable"
    return {"ok": True, "db": db, "llm": s.llm_provider, "voice": s.voice_provider,
            "ledger_allow_unreviewed": s.ledger_allow_unreviewed, "setup": setup}


@api.get("/health/sarvam", tags=["health"])
def health_sarvam():
    """Live check of Sarvam speech, voice and model. Result kept for an hour (it costs credits)."""
    from app.services import sarvam_check

    with tx() as conn:
        return sarvam_check.run(conn)


app.include_router(api)

# In production one service serves both the API and the built web app (same origin,
# so no CORS). WEB_DIST points at apps/web/dist; unset in local development.
_web_dist = get_settings().web_dist
if _web_dist and Path(_web_dist, "index.html").is_file():
    _root = Path(_web_dist).resolve()
    app.mount("/assets", StaticFiles(directory=_root / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        # Real files (icon.svg, ...) are served as-is; every other route is the React app.
        if path.startswith("api/"):
            raise ApiError(404, "NOT_FOUND", "No such API route")
        file = (_root / path).resolve()
        if path and file.is_file() and _root in file.parents:
            return FileResponse(file)
        return FileResponse(_root / "index.html")
