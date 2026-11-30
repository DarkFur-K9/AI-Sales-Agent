"""Background Recovery Worker for transient failures.

Polls messages stuck in 'pending_retry' (e.g. from Groq rate limits, DB timeouts,
or network drops) and processes them through the AI Orchestrator without data loss.

Specification §5 & §8 Phase 12: Failures do not silently lose messages.
"""

import asyncio
import logging
from typing import Optional
import asyncpg

from app.database.connection import close_db_pool, get_db_pool, init_db_pool

logger = logging.getLogger("casagrand.workers.recovery")


async def run_recovery_cycle(pool: asyncpg.Pool) -> int:
    """Fetch and reprocess pending_retry messages."""
    from app.ai.orchestrator import AIOrchestrator
    from app.whatsapp.client import WhatsAppClient

    orch = AIOrchestrator(pool=pool)
    wa_client = WhatsAppClient()
    processed_count = 0

    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT m.id, m.customer_id, m.content, m.wa_message_id, c.phone_number
            FROM messages m
            JOIN customers c ON m.customer_id = c.id
            WHERE m.processing_status = 'pending_retry' AND m.direction = 'inbound'
            ORDER BY m.received_at ASC
            LIMIT 10;
            """
        )

    for row in rows:
        msg_id = row["id"]
        customer_id = row["customer_id"]
        content = row["content"]
        phone = row["phone_number"]
        wa_id = row["wa_message_id"]

        logger.info(f"Retrying pending message {msg_id} for customer {customer_id}")

        try:
            # Process turn through orchestrator
            res = await orch.handle_turn(
                incoming_message=content,
                customer_id=customer_id,
                phone_number=phone,
                wa_message_id=wa_id,
            )
            reply = res.get("reply", "")

            # Dispatch reply via WhatsApp client
            if reply and phone:
                await wa_client.send_text_message(to_phone=phone, text=reply)

            # Mark message as processed
            async with pool.acquire() as conn:
                await conn.execute(
                    "UPDATE messages SET processing_status = 'processed' WHERE id = $1;",
                    msg_id,
                )
            processed_count += 1
        except Exception as e:
            logger.error(f"Recovery failed for message {msg_id}: {e}")
            # Retain in pending_retry or update retry counter if needed

    return processed_count


async def run_recovery_worker(interval_seconds: int = 60):
    """Continuously poll and recover messages stuck in pending_retry."""
    pool = await init_db_pool()
    logger.info(f"Recovery worker started (polling every {interval_seconds}s)")
    try:
        while True:
            try:
                recovered = await run_recovery_cycle(pool)
                if recovered > 0:
                    logger.info(f"Recovered {recovered} pending message(s)")
            except Exception as e:
                logger.error(f"Error in recovery worker loop: {e}")
            await asyncio.sleep(interval_seconds)
    finally:
        await close_db_pool()


if __name__ == "__main__":
    asyncio.run(run_recovery_worker())
