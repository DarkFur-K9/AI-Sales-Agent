from datetime import datetime, timezone
from typing import Any, Dict
from fastapi import APIRouter, Depends
from app.api.dependencies import get_current_settings
from app.config import Settings
from app.database.connection import check_db_health

router = APIRouter(tags=["Health"])


@router.get("/health", summary="Service health check")
async def health_check(settings: Settings = Depends(get_current_settings)) -> Dict[str, Any]:
    """Return service status, version, and external service configuration states."""
    db_healthy = await check_db_health() if settings.SUPABASE_DB_URL else None

    return {
        "status": "healthy",
        "app_name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.ENVIRONMENT,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "services": {
            "database": "connected" if db_healthy else ("configured (unreachable)" if settings.SUPABASE_DB_URL else "unconfigured"),
            "ai": "configured" if settings.GROQ_API_KEY else "unconfigured (Phase 5)",
            "whatsapp": "configured" if settings.WHATSAPP_ACCESS_TOKEN else "unconfigured (Phase 7)",
        },
    }
