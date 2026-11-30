"""Database connection pool management using asyncpg."""

import logging
from typing import Optional
import asyncpg
from app.config import get_settings
from app.core.exceptions import ExternalServiceError

logger = logging.getLogger("casagrand.database")

_pool: Optional[asyncpg.Pool] = None


async def init_db_pool() -> Optional[asyncpg.Pool]:
    """Initialize asyncpg connection pool if SUPABASE_DB_URL is provided."""
    global _pool
    settings = get_settings()

    if not settings.SUPABASE_DB_URL:
        logger.warning("SUPABASE_DB_URL not configured. Database pool will not be started.")
        return None

    try:
        # SSL is required by Supabase PostgreSQL
        _pool = await asyncpg.create_pool(
            dsn=settings.SUPABASE_DB_URL,
            min_size=2,
            max_size=10,
            command_timeout=60,
            ssl="require" if "supabase.co" in settings.SUPABASE_DB_URL else None,
        )
        logger.info("Successfully initialized PostgreSQL connection pool.")
        return _pool
    except Exception as e:
        logger.error(f"Failed to connect to database: {e}")
        raise ExternalServiceError(
            message="Database connection failed",
            details={"error": str(e)},
        )


async def close_db_pool() -> None:
    """Close active database connection pool."""
    global _pool
    if _pool:
        await _pool.close()
        _pool = None
        logger.info("Closed PostgreSQL connection pool.")


def get_db_pool() -> Optional[asyncpg.Pool]:
    """Get the active database connection pool."""
    return _pool


async def check_db_health() -> bool:
    """Check whether database connection pool is active and responding."""
    pool = get_db_pool()
    if not pool:
        return False
    try:
        async with pool.acquire() as conn:
            res = await conn.fetchval("SELECT 1;")
            return res == 1
    except Exception as e:
        logger.error(f"Database health check failed: {e}")
        return False
