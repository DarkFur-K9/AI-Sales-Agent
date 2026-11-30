"""Shortlist and Lead repositories with customer isolation."""

from typing import Any, Dict, List, Optional
from uuid import UUID
import asyncpg
from app.database.models import LeadStage, Shortlist
from app.database.repositories.base import BaseRepository


class ShortlistRepository(BaseRepository):
    """Repository managing customer property shortlists."""

    async def add_to_shortlist(
        self, customer_id: UUID, property_id: UUID, reason: Optional[str] = None
    ) -> Shortlist:
        """Add property to customer's active shortlist."""
        query = """
            INSERT INTO shortlists (customer_id, property_id, reason, is_active, shortlisted_at)
            VALUES ($1, $2, $3, TRUE, NOW())
            ON CONFLICT (customer_id, property_id) DO UPDATE SET
                is_active = TRUE,
                reason = COALESCE(EXCLUDED.reason, shortlists.reason),
                shortlisted_at = NOW(),
                rejection_reason = NULL,
                rejected_at = NULL
            RETURNING *;
        """
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(query, customer_id, property_id, reason)
            return Shortlist.model_validate(dict(row))

    async def get_customer_shortlist(self, customer_id: UUID, active_only: bool = True) -> List[Shortlist]:
        """Fetch shortlists strictly scoped to customer_id."""
        clauses = ["customer_id = $1"]
        if active_only:
            clauses.append("is_active = TRUE")

        query = f"SELECT * FROM shortlists WHERE {' AND '.join(clauses)} ORDER BY shortlisted_at DESC;"
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(query, customer_id)
            return [Shortlist.model_validate(dict(r)) for r in rows]

    async def remove_from_shortlist(
        self, customer_id: UUID, property_id: UUID, rejection_reason: Optional[str] = None
    ) -> Optional[Shortlist]:
        """Mark a property as inactive in customer's shortlist with optional rejection reason."""
        query = """
            UPDATE shortlists
            SET is_active = FALSE,
                rejection_reason = $3,
                rejected_at = NOW()
            WHERE customer_id = $1 AND property_id = $2
            RETURNING *;
        """
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(query, customer_id, property_id, rejection_reason)
            return Shortlist.model_validate(dict(row)) if row else None


class LeadRepository(BaseRepository):
    """Repository managing lead lifecycle stages and transitions."""

    async def record_stage_transition(
        self,
        customer_id: UUID,
        stage: str,
        previous_stage: Optional[str] = None,
        trigger_reason: Optional[str] = None,
        qualification_scores: Optional[Dict[str, Any]] = None,
    ) -> LeadStage:
        """Record stage transition in audit log and update customer profile atomically."""
        async with self.pool.acquire() as conn:
            async with conn.transaction():
                row = await conn.fetchrow(
                    """
                    INSERT INTO lead_stages (
                        customer_id, stage, previous_stage, trigger_reason, qualification_scores
                    ) VALUES ($1, $2, $3, $4, $5::jsonb)
                    RETURNING *;
                    """,
                    customer_id,
                    stage,
                    previous_stage,
                    trigger_reason,
                    self.to_jsonb(qualification_scores or {}),
                )
                await conn.execute(
                    "UPDATE customer_profiles SET lead_stage = $2, updated_at = NOW() WHERE customer_id = $1;",
                    customer_id, stage
                )
                data = dict(row)
                data["qualification_scores"] = self.parse_jsonb(data.get("qualification_scores"))
                return LeadStage.model_validate(data)

    async def get_stage_history(self, customer_id: UUID) -> List[LeadStage]:
        """Retrieve lead transition audit log scoped to customer_id."""
        query = "SELECT * FROM lead_stages WHERE customer_id = $1 ORDER BY changed_at DESC;"
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(query, customer_id)
            results = []
            for r in rows:
                d = dict(r)
                d["qualification_scores"] = self.parse_jsonb(d.get("qualification_scores"))
                results.append(LeadStage.model_validate(d))
            return results
