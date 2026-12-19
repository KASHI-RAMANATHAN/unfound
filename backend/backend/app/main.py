from contextlib import asynccontextmanager
from collections.abc import AsyncIterator
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pathlib import Path
from app.api.v1 import api_router
from app.core.config import get_settings
from app.core.database import close_db
from app.core.errors import register_exception_handlers
from app.core.logging import get_logger, setup_logging
from app.modules.security.headers import SecurityHeadersMiddleware
from app.modules.security.rate_limit import RateLimitMiddleware
import app.modules.models  # noqa: F401

setup_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    logger.info("Starting %s v0.5.0", get_settings().app_name)
    yield
    await close_db()

def create_app() -> FastAPI:
    settings = get_settings()
    settings.validate_production()
    app = FastAPI(
        title=settings.app_name,
        description="India-first independent discovery platform — Find things worth finding.",
        version="0.5.0",
        docs_url="/docs" if not settings.is_production else None,
        redoc_url="/redoc" if not settings.is_production else None,
        openapi_url="/openapi.json" if not settings.is_production else None,
        lifespan=lifespan,
    )
    # Order matters: the last middleware added is the outermost one. CORS sits
    # outside the rate limiter so 429 responses still carry CORS headers, and
    # security headers apply to every response including errors.
    app.add_middleware(RateLimitMiddleware)
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=settings.cors_allow_credentials, allow_methods=["*"], allow_headers=["*"])
    app.add_middleware(SecurityHeadersMiddleware)
    register_exception_handlers(app)
    app.include_router(api_router, prefix=settings.api_v1_prefix)

    # Local copies of official source photographs (rights tracked in evidence).
    static_dir = Path(__file__).resolve().parent.parent / "static"
    static_dir.mkdir(parents=True, exist_ok=True)
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    @app.get("/")
    async def root():
        payload = {"name": settings.app_name, "version": "0.5.0", "tagline": "Find things worth finding.", "health": f"{settings.api_v1_prefix}/health"}
        if not settings.is_production:
            payload["docs"] = "/docs"
        return payload
    return app

app = create_app()
