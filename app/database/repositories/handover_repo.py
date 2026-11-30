"""Repository for Handover Requests in PostgreSQL.

Follows Specification §4.12, §8 Phase 11, and Edge Cases §12.
"""

import json
import logging
from typing import Any, Dict, List, Optional
from uuid import UUID

import asyncpg

from app.database.repositories.base import BaseRepository

logger = logging.getLogger("casagrand.database.handover")


class HandoverRepository(BaseRepository):
    """Repository handling CRUD and queries for handover_requests table."""

    async def get_active_handover(
        self, customer_id: UUID, handover_type: Optional[str] = None
    ) -> Optional[asyncpg.Record]:
        """Fetch pending/assigned handover for customer to prevent duplicate requests."""
        async with self.pool.acquire() as conn:
            if handover_type:
                query = """
                    SELECT * FROM handover_requests
                    WHERE customer_id = $1 AND handover_type = $2 AND status IN ('pending', 'assigned')
                    ORDER BY created_at DESC
                    LIMIT 1;
                """
                return await conn.fetchrow(query, customer_id, handover_type)
            else:
                query = """
                    SELECT * FROM handover_requests
                    WHERE customer_id = $1 AND status IN ('pending', 'assigned')
                    ORDER BY created_at DESC
                    LIMIT 1;
                """
                return await conn.fetchrow(query, customer_id)

    async def create_handover(
        self,
        customer_id: UUID,
        handover_type: str,
        reason: Optional[str],
        context_summary: Optional[str],
        customer_snapshot: Dict[str, Any],
        assigned_executive: Optional[str] = None,
        is_simulated: bool = True,
    ) -> asyncpg.Record:
        """Create a new handover request."""
        query = """
            INSERT INTO handover_requests (
                customer_id,
                handover_type,
                status,
                reason,
                context_summary,
                customer_snapshot,
                assigned_executive,
                is_simulated,
                created_at
            ) VALUES (
                $1, $2, 'pending', $3, $4, $5, $6, $7, NOW()
            )
            RETURNING *;
        """
        snapshot_json = json.dumps(customer_snapshot) if customer_snapshot else "{}"
        async with self.pool.acquire() as conn:
            return await conn.fetchrow(
                query,
                customer_id,
                handover_type,
                reason,
                context_summary,
                snapshot_json,
                assigned_executive,
                is_simulated,
            )

    async def update_status(
        self, handover_id: UUID, status: str, resolved: bool = False
    ) -> Optional[asyncpg.Record]:
        """Update status of a handover request."""
        if resolved:
            query = """
                UPDATE handover_requests
                SET status = $2, resolved_at = NOW()
                WHERE id = $1
                RETURNING *;
            """
        else:
            query = """
                UPDATE handover_requests
                SET status = $2
                WHERE id = $1
                RETURNING *;
            """
        async with self.pool.acquire() as conn:
            return await conn.fetchrow(query, handover_id, status)

    async def get_handovers_by_customer(
        self, customer_id: UUID, limit: int = 10
    ) -> List[asyncpg.Record]:
        """Fetch all handovers for a customer."""
        query = """
            SELECT * FROM handover_requests
            WHERE customer_id = $1
            ORDER BY created_at DESC
            LIMIT $2;
        """
        async with self.pool.acquire() as conn:
            return await conn.fetch(query, customer_id, limit)
