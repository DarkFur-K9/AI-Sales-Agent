"""Base repository class providing common database operations."""

import json
from typing import Any, Dict, List, Optional
from uuid import UUID
import asyncpg


class BaseRepository:
    """Base repository with parameterized query helpers."""

    def __init__(self, pool: asyncpg.Pool):
        self.pool = pool

    @staticmethod
    def to_jsonb(data: Any) -> str:
        """Encode Python dict or list to JSON string for Postgres JSONB parameter."""
        return json.dumps(data)

    @staticmethod
    def parse_jsonb(val: Any) -> Any:
        """Parse asyncpg json/jsonb value if returned as string."""
        if isinstance(val, str):
            try:
                return json.loads(val)
            except Exception:
                return val
        return val
