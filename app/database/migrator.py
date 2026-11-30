"""Casagrand Database Migration Runner.

Executes SQL migration files in transactional order.
Supports both direct PostgreSQL URLs (Supabase) and local testing.
"""

import os
import glob
from pathlib import Path
from typing import List, Tuple
import asyncpg
from app.core.logging import setup_logging

logger = setup_logging()

MIGRATIONS_DIR = Path(__file__).parent / "migrations"


async def get_applied_migrations(conn: asyncpg.Connection) -> List[str]:
    """Retrieve list of already applied migration names."""
    await conn.execute("""
        CREATE TABLE IF NOT EXISTS _schema_migrations (
            version VARCHAR(255) PRIMARY KEY,
            applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
    """)
    rows = await conn.fetch("SELECT version FROM _schema_migrations ORDER BY version ASC;")
    return [r["version"] for r in rows]


async def run_migrations(db_url: str) -> List[str]:
    """Execute pending SQL migrations inside transactions."""
    applied: List[str] = []
    migration_files = sorted(glob.glob(str(MIGRATIONS_DIR / "*.sql")))

    conn = await asyncpg.connect(db_url)
    try:
        already_applied = set(await get_applied_migrations(conn))

        for file_path in migration_files:
            version = Path(file_path).name
            if version in already_applied:
                logger.info(f"Migration {version} already applied. Skipping.")
                continue

            logger.info(f"Applying migration: {version}")
            with open(file_path, "r", encoding="utf-8") as f:
                sql_content = f.read()

            async with conn.transaction():
                await conn.execute(sql_content)
                await conn.execute(
                    "INSERT INTO _schema_migrations (version) VALUES ($1);",
                    version
                )
            applied.append(version)
            logger.info(f"Successfully applied migration: {version}")

    finally:
        await conn.close()

    return applied
