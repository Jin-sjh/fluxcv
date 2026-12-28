"""
fluxCV Backend - Main Application Entry Point
AI-powered resume assistant backend
"""

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager

from app.config import settings
from app.db.connection import close_database
from app.db.migrations import ensure_schema
from app.db.seed import seed_demo_data
from app.services.accounts import ensure_demo_account
from app.utils import setup_logging, get_logger
from app.exceptions import FluxCVException
from app.services.llm_profiles import (
    resolve_profile,
    resolve_requires_api_key,
    validate_provider_value,
)
from app.routes import api_router, uploads_public_router
from app.security import AuthGate
from app.middleware.security_headers import (
    SecurityHeadersMiddleware,
    security_headers_for_scope,
)

setup_logging(level=settings.LOG_LEVEL)
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events"""
    logger.info(f"Starting {settings.APP_NAME} v{settings.APP_VERSION}")
    profile = resolve_profile(settings.FLUXCV_PROVIDER, settings.FLUXCV_BASE_URL)
    requires_key = resolve_requires_api_key(profile, settings.FLUXCV_BASE_URL)
    llm_available = bool(settings.FLUXCV_API_KEY) or not requires_key
    logger.info(
        f"LLM provider: {profile.id}, requires API key: {requires_key}, available: {llm_available}"
    )
    # 场景模板配置无效时在这里抛出，服务不带着坏模板启动
    from app.modules.resume_structure.templates import get_templates
    logger.info(f"Scenario templates loaded: {', '.join(get_templates())}")
    if not (settings.FLUXCV_ADMIN_TOKEN or "").strip():
        # Protected routes return 503 until the token is set; the value is never logged.
        logger.warning("FLUXCV_ADMIN_TOKEN is not set: all protected /api routes will return 503")
    if not settings.fluxcv_jwt_secret:
        # Auth endpoints return 503 until the secret is set; the value is never logged.
        logger.warning(
            "FLUXCV_JWT_SECRET is not set: register/login and session checks will return 503"
        )
    from app.modules.resume_import.suggestion_tasks import suggestion_task_manager

    try:
        schema_version = ensure_schema()
        logger.info("Database schema ready at version %s", schema_version)
        if settings.FLUXCV_SEED_DEMO_DATA:
            seeded = seed_demo_data()
            logger.info(
                "Demo data seeded: profiles inserted=%s skipped=%s chat_sessions inserted=%s",
                seeded["profiles_inserted"],
                seeded["profiles_skipped"],
                seeded["chat_sessions_inserted"],
            )
        # 演示账号预置（Decision 8）：开关+密码齐备才创建/同步，幂等。
        ensure_demo_account()
        suggestion_task_manager.clear()
        yield
    finally:
        try:
            await suggestion_task_manager.shutdown()
        finally:
            close_database()
            logger.info("Shutting down application")


app = FastAPI(
    title=settings.APP_NAME,
    description="AI-powered resume assistant backend - 千面千变，让每一份投递都精准命中招聘需求",
    version=settings.APP_VERSION,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

from app.services.llm_purposes import validate_all  # noqa: E402
from app.modules.tag_vocabulary.vocabulary import validate_vocabulary_at_startup  # noqa: E402

# Fail at startup if an LLM_PURPOSE_* override is invalid.
validate_all()
# Fail at startup if FLUXCV_PROVIDER is not a supported provider.
validate_provider_value(settings.FLUXCV_PROVIDER)
# Fail at startup if the built-in tag vocabulary is malformed.
validate_vocabulary_at_startup()

# Added before CORS so that CORS is the outer layer: its headers also reach the 401/503 responses.
app.add_middleware(AuthGate)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Outermost layer: every response (CORS preflight, AuthGate 401/503, business payloads) carries security headers.
app.add_middleware(SecurityHeadersMiddleware)


@app.exception_handler(FluxCVException)
async def fluxcv_exception_handler(request: Request, exc: FluxCVException):
    """Handle custom exceptions"""
    # Auth failures (app/security.py) set log_level="warning" so probes are not logged as errors.
    log = logger.warning if getattr(exc, "log_level", "error") == "warning" else logger.error
    log(f"FluxCVException: {exc.message}")
    return JSONResponse(
        status_code=getattr(exc, "status_code", 400),
        content=exc.to_dict(),
        headers=exc.headers or None,
    )


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """Handle HTTP exceptions"""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "status": "error",
            "code": "HTTP_ERROR",
            "message": exc.detail,
        }
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Handle unexpected exceptions"""
    import traceback
    logger.error(f"Unexpected error: {exc}", exc_info=True)
    logger.error(f"Traceback: {traceback.format_exc()}")
    # Starlette's ServerErrorMiddleware handles Exception outside user middleware,
    # so SecurityHeadersMiddleware never sees this response: add the headers here.
    headers = dict(security_headers_for_scope(request.scope))
    return JSONResponse(
        status_code=500,
        content={
            "status": "error",
            "code": "INTERNAL_ERROR",
            "message": "An unexpected error occurred",
        },
        headers=headers,
    )


app.include_router(api_router)
# 上传的 Logo 图片按随机文件名公开读取（变更 resume-school-tags-company-logos）。
app.include_router(uploads_public_router)


@app.get("/health")
async def health_check():
    """Health check endpoint for monitoring"""
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "status": "healthy",
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.DEBUG,
    )
