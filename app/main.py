from contextlib import asynccontextmanager
from typing import AsyncGenerator
from fastapi import FastAPI, Request, Response, status
from fastapi.responses import JSONResponse
from app.api.routes.admin import router as admin_router
from app.api.routes.health import router as health_router
from app.api.routes.webhook import router as webhook_router
from app.config import get_settings
from app.core.exceptions import AppError, app_error_handler, generic_error_handler
from app.core.logging import setup_logging
from app.core.security import global_rate_limiter
from app.database.connection import close_db_pool, init_db_pool


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Manage application startup and shutdown lifecycle events."""
    settings = get_settings()
    logger = setup_logging(debug=settings.DEBUG)
    logger.info(f"Starting {settings.APP_NAME} v{settings.APP_VERSION} [{settings.ENVIRONMENT}]")

    # Initialize DB pool if configured
    await init_db_pool()

    yield

    # Shutdown DB pool gracefully
    await close_db_pool()
    logger.info(f"Shutting down {settings.APP_NAME}")


def create_app() -> FastAPI:
    """Application factory for FastAPI."""
    settings = get_settings()

    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="Autonomous AI-powered WhatsApp Sales Agent for Casagrand Properties",
        lifespan=lifespan,
    )

    # Rate Limiting Middleware (Sliding Window per client IP)
    @app.middleware("http")
    async def rate_limit_middleware(request: Request, call_next):
        client_ip = request.client.host if request.client else "unknown"
        # Apply rate limit to webhook and public endpoints (exclude health check)
        if not request.url.path.startswith("/health"):
            allowed, remaining = global_rate_limiter.is_allowed(client_ip, max_requests=120)
            if not allowed:
                return JSONResponse(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    content={"detail": "Too many requests. Please slow down."},
                )

        response = await call_next(request)
        return response

    # Register Exception Handlers
    app.add_exception_handler(AppError, app_error_handler)  # type: ignore
    app.add_exception_handler(Exception, generic_error_handler)

    # Register Routers
    app.include_router(health_router)
    app.include_router(webhook_router)
    app.include_router(admin_router)

    return app


app = create_app()


if __name__ == "__main__":
    import os
    import uvicorn

    port = int(os.environ.get("PORT", 8000))
    uvicorn.run("app.main:app", host="0.0.0.0", port=port)
