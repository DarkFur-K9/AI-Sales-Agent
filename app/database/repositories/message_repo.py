"""Message repository for idempotent WhatsApp conversation storage."""

from typing import Any, Dict, List, Optional
from uuid import UUID
import asyncpg
from app.database.models import Message
from app.database.repositories.base import BaseRepository


class MessageRepository(BaseRepository):
    """Repository managing message history with customer isolation and idempotency."""

    async def save_message(
        self,
        customer_id: UUID,
        wa_message_id: str,
        direction: str,
        content: Optional[str] = None,
        message_type: str = "text",
        conversation_id: Optional[UUID] = None,
        metadata: Optional[Dict[str, Any]] = None,
        processing_status: str = "received",
        tokens_used: int = 0,
    ) -> Optional[Message]:
        """Save a message idempotently using wa_message_id."""
        query = """
            INSERT INTO messages (
                customer_id, wa_message_id, direction, content,
                message_type, conversation_id, metadata, processing_status, tokens_used
            ) VALUES ($1, $2, $3, $4, $5, $6, $7::jsonb, $8, $9)
            ON CONFLICT (wa_message_id) DO NOTHING
            RETURNING *;
        """
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                query,
                customer_id,
                wa_message_id,
                direction,
                content,
                message_type,
                conversation_id,
                self.to_jsonb(metadata or {}),
                processing_status,
                tokens_used,
            )
            if not row:
                # Duplicate message detected
                return None
            data = dict(row)
            data["metadata"] = self.parse_jsonb(data.get("metadata"))
            return Message.model_validate(data)

    async def get_recent_messages(self, customer_id: UUID, limit: int = 10) -> List[Message]:
        """Fetch recent messages strictly scoped to a given customer_id."""
        query = """
            SELECT * FROM messages
            WHERE customer_id = $1
            ORDER BY received_at DESC
            LIMIT $2;
        """
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(query, customer_id, limit)
            messages = []
            for r in reversed(rows):  # return in chronological order
                d = dict(r)
                d["metadata"] = self.parse_jsonb(d.get("metadata"))
                messages.append(Message.model_validate(d))
            return messages
