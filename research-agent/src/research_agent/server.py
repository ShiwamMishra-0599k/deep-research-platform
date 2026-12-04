"""FastAPI server — Redis lifespan + POST /research SSE endpoint."""
from __future__ import annotations

import hmac
import logging
from contextlib import asynccontextmanager

import coloredlogs
from fastapi import Depends, FastAPI, Header, HTTPException, status
from fastapi.responses import JSONResponse, StreamingResponse
from prometheus_fastapi_instrumentator import Instrumentator

from research_agent.config import get_settings
from research_agent.http_handler import ResearchRequest, stream_research
from research_agent.infrastructure.redis_client import (
    connect_redis,
    disconnect_redis,
    get_redis,
)

settings = get_settings()
coloredlogs.install(level=settings.LOG_LEVEL)
logger = logging.getLogger(__name__)


def require_internal_key(x_internal_key: str = Header(default="")) -> None:
    if not hmac.compare_digest(x_internal_key.encode(), settings.INTERNAL_API_KEY.encode()):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Unauthorized")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting Lumen Research Agent")
    await connect_redis()
    logger.info("Research Agent ready on port %d", settings.PORT)
    yield
    logger.info("Shutting down Research Agent")
    await disconnect_redis()
    logger.info("Research Agent stopped")


def create_app() -> FastAPI:
    app = FastAPI(
        title="Lumen Research Agent",
        version="1.0.0",
        lifespan=lifespan,
    )

    # Server-to-server only: no CORS, and metrics need the internal key too.
    Instrumentator().instrument(app).expose(app, dependencies=[Depends(require_internal_key)])

    @app.get("/health", tags=["health"])
    async def health():
        return {"status": "ok"}

    @app.get("/health/ready", tags=["health"])
    async def health_ready():
        checks = {}
        try:
            await get_redis().ping()
            checks["redis"] = "ok"
        except Exception:
            logger.exception("redis readiness check failed")
            checks["redis"] = "error"
        checks["nvidia"] = "configured" if settings.NVIDIA_API_KEY else "missing"
        checks["openrouter"] = "configured" if settings.OPENROUTER_API_KEY else "missing"
        checks["openai"] = "configured" if settings.OPENAI_API_KEY else "missing"
        checks["exa"] = "configured" if settings.EXA_API_KEY else "missing"
        checks["tavily"] = "configured" if settings.TAVILY_API_KEY else "missing"

        llm_ok = settings.NVIDIA_API_KEY or settings.OPENROUTER_API_KEY or settings.OPENAI_API_KEY
        search_ok = settings.EXA_API_KEY or settings.TAVILY_API_KEY
        all_ok = checks["redis"] == "ok" and llm_ok and search_ok
        return JSONResponse(
            content={"status": "ready" if all_ok else "degraded", "checks": checks},
            status_code=200 if all_ok else 503,
        )

    @app.post("/research", tags=["research"], dependencies=[Depends(require_internal_key)])
    async def research(req: ResearchRequest):
        """Stream research progress as SSE.

        Events: `checkpoint` (progress), `blocks` (final blocks), `clarification`,
        `error`, `done`.
        """
        return StreamingResponse(
            stream_research(req),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    return app
