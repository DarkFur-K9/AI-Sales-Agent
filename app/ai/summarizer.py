"""Background Conversation Summarizer.

Periodically generates concise summaries of older conversations to compress
token usage and retain long-term memory for returning customers.
"""

import logging
from typing import List, Optional
from uuid import UUID
import asyncpg

from app.ai.groq_client import GroqClientWrapper
from app.database.connection import get_db_pool
from app.database.repositories.customer_repo import CustomerRepository
from app.database.repositories.message_repo import MessageRepository

logger = logging.getLogger("casagrand.ai.summarizer")


class ConversationSummarizer:
    """Summarizes extended conversation history into compact memory snippets."""

    def __init__(self, pool: Optional[asyncpg.Pool] = None, groq_client: Optional[GroqClientWrapper] = None):
        self.pool = pool or get_db_pool()
        self.groq_client = groq_client or GroqClientWrapper()

    async def summarize_if_needed(self, customer_id: UUID, message_threshold: int = 10) -> Optional[str]:
        """Trigger AI summarization if conversation length exceeds message_threshold."""
        if not self.pool or not self.groq_client.is_configured:
            return None

        message_repo = MessageRepository(self.pool)
        customer_repo = CustomerRepository(self.pool)

        # Check total messages for this customer
        messages = await message_repo.get_recent_messages(customer_id, limit=25)
        if len(messages) < message_threshold:
            return None

        # Build transcript for summarization
        transcript = []
        for m in messages:
            sender = "Customer" if m.direction == "inbound" else "Casagrand AI"
            transcript.append(f"{sender}: {m.content or ''}")

        prompt = (
            "Summarize the following customer real estate conversation in 2-3 concise sentences. "
            "Highlight their key requirements, budget, shortlisted projects, and any concerns:\n\n"
            + "\n".join(transcript)
        )

        try:
            res = await self.groq_client.chat_completion(
                messages=[
                    {"role": "system", "content": "You are a professional real estate CRM summarizer."},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.2,
                max_retries=1,
            )
            summary = (res.get("content") or "").strip()
            if summary:
                # Store compressed summary in customer_profiles
                await customer_repo.update_profile(customer_id, {"ai_summary": summary})
                logger.info(f"Updated conversation summary for customer {customer_id}")
                return summary
        except Exception as e:
            logger.warning(f"Summarization skipped due to error: {e}")

        return None
