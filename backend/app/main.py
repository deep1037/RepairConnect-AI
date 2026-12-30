import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1 import (
    audit_webhooks,
    auth,
    calls,
    dashboard,
    health,
    knowledge_eval,
    operations,
)
from app.core.config import get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging, correlation_id_var
from app.core.security import get_client_ip, rate_limiter
from app.db.postgres import Base, get_engine, get_session_factory
from app.db.seed import seed_database


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    configure_logging(settings.LOG_LEVEL)
    try:
        engine = get_engine()
        Base.metadata.create_all(bind=engine)
        SessionLocal = get_session_factory()
        with SessionLocal() as db:
            seed_database(db)
    except Exception as exc:
        # Allow app to boot cleanly for diagnostic /health checks even if DB is starting
        import logging
        logging.getLogger(__name__).warning("Startup DB init warning: %s", exc)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.APP_NAME,
        description=(
            "Enterprise Multi-Agent Voice AI & Technician Scheduling Platform built with "
            "FastAPI, LangGraph, LangChain, Hybrid RAG (BM25 + TF-IDF RRF), PostgreSQL, MongoDB, "
            "and LangSmith observability."
        ),
        version="2.0.0",
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def request_context_and_rate_limit(request: Request, call_next):
        cid = request.headers.get("X-Correlation-ID") or f"req-{uuid.uuid4().hex[:10]}"
        token = correlation_id_var.set(cid)
        start = time.perf_counter()

        # Skip rate limit on health & docs
        path = request.url.path
        if not path.startswith(("/api/v1/health", "/docs", "/redoc", "/openapi.json")):
            allowed, retry_after = rate_limiter.is_allowed(
                get_client_ip(request), settings.RATE_LIMIT_REQUESTS_PER_MINUTE
            )
            if not allowed:
                correlation_id_var.reset(token)
                return JSONResponse(
                    status_code=429,
                    headers={"Retry-After": str(retry_after)},
                    content={"error": {"code": "RATE_LIMITED", "message": "Too many requests", "correlation_id": cid}},
                )

        try:
            response = await call_next(request)
            response.headers["X-Correlation-ID"] = cid
            response.headers["X-Process-Time-Ms"] = str(round((time.perf_counter() - start) * 1000.0, 2))
            response.headers["X-Content-Type-Options"] = "nosniff"
            response.headers["X-Frame-Options"] = "DENY"
            return response
        finally:
            correlation_id_var.reset(token)

    register_exception_handlers(app)

    prefix = settings.API_V1_PREFIX
    app.include_router(health.router, prefix=prefix)
    app.include_router(auth.router, prefix=prefix)
    app.include_router(dashboard.router, prefix=prefix)
    app.include_router(calls.router, prefix=prefix)
    app.include_router(operations.visits_router, prefix=prefix)
    app.include_router(operations.techs_router, prefix=prefix)
    app.include_router(operations.customers_router, prefix=prefix)
    app.include_router(operations.waitlist_router, prefix=prefix)
    app.include_router(operations.reviews_router, prefix=prefix)
    app.include_router(knowledge_eval.kb_router, prefix=prefix)
    app.include_router(knowledge_eval.eval_router, prefix=prefix)
    app.include_router(audit_webhooks.audit_router, prefix=prefix)
    app.include_router(audit_webhooks.webhook_router, prefix=prefix)

    @app.get("/")
    def root():
        return {
            "name": settings.APP_NAME,
            "version": "2.0.0",
            "docs": "/docs",
            "health": f"{prefix}/health",
            "effective_llm_mode": settings.effective_llm_mode,
        }

    return app


app = create_app()
