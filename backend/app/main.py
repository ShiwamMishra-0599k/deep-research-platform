import logging

import httpx
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from sqlalchemy import text
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .db import engine
from . import limits
from .routers import auth, conversations, research

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

app = FastAPI(title="Lumen Backend", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Authorization"],
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/health/ready")
def ready() -> JSONResponse:
    """Readiness: 503 unless DB, Redis and the agent all answer. Schema is owned by Alembic."""
    checks: dict[str, str] = {}
    for name, probe in (
        ("db", _db_ping),
        ("redis", lambda: limits.r.ping()),
        ("agent", lambda: httpx.get(f"{settings.research_agent_url}/health", timeout=3).raise_for_status()),
    ):
        try:
            probe()
            checks[name] = "ok"
        except Exception:
            logging.getLogger(__name__).exception("readiness check %s failed", name)
            checks[name] = "error"
    ok = all(v == "ok" for v in checks.values())
    return JSONResponse({"status": "ok" if ok else "degraded", "checks": checks}, 200 if ok else 503)


def _db_ping() -> None:
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))


app.include_router(auth.router)
app.include_router(conversations.router)
app.include_router(research.router)
