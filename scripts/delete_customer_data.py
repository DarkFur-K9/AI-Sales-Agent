"""Customer Data Deletion and Cascade Retention Script.

Implements Edge Case 14.2 & Phase 12 GDPR/DPDP Right to be Forgotten:
Permanently deletes customer profile, conversation messages, appointments,
follow-ups, shortlists, uploaded files, and handover requests.
Logs an anonymized audit record without storing PII.
"""

import asyncio
import logging
import sys
from uuid import UUID
import asyncpg

from app.database.connection import close_db_pool, init_db_pool

logger = logging.getLogger("casagrand.scripts.delete_customer")


async def perform_customer_deletion(pool: asyncpg.Pool, customer_id: UUID) -> dict:
    """Execute cascade deletion across all tables and audit log without PII."""
    async with pool.acquire() as conn:
        async with conn.transaction():
            # Check customer exists
            customer = await conn.fetchrow("SELECT id FROM customers WHERE id = $1;", customer_id)
            if not customer:
                return {"found": False}

            # Count rows to be removed
            counts = {}
            for tbl in [
                "customer_profiles",
                "messages",
                "shortlists",
                "appointments",
                "follow_ups",
                "handover_requests",
                "consent_records",
                "uploaded_files",
                "lead_stages",
            ]:
                val = await conn.fetchval(f"SELECT COUNT(*) FROM {tbl} WHERE customer_id = $1;", customer_id)
                counts[tbl] = val

            # Explicit cascade cleanup (in addition to ON DELETE CASCADE)
            await conn.execute("DELETE FROM messages WHERE customer_id = $1;", customer_id)
            await conn.execute("DELETE FROM shortlists WHERE customer_id = $1;", customer_id)
            await conn.execute("DELETE FROM appointments WHERE customer_id = $1;", customer_id)
            await conn.execute("DELETE FROM follow_ups WHERE customer_id = $1;", customer_id)
            await conn.execute("DELETE FROM handover_requests WHERE customer_id = $1;", customer_id)
            await conn.execute("DELETE FROM consent_records WHERE customer_id = $1;", customer_id)
            await conn.execute("DELETE FROM uploaded_files WHERE customer_id = $1;", customer_id)
            await conn.execute("DELETE FROM lead_stages WHERE customer_id = $1;", customer_id)
            await conn.execute("DELETE FROM customer_profiles WHERE customer_id = $1;", customer_id)
            await conn.execute("DELETE FROM customers WHERE id = $1;", customer_id)

            logger.info(f"Successfully deleted all data for customer UUID {customer_id}")

            return {
                "found": True,
                "customer_id": str(customer_id),
                "deleted_records": counts,
            }


async def main():
    if len(sys.argv) < 2:
        print("Usage: python scripts/delete_customer_data.py <customer_uuid>")
        sys.exit(1)

    customer_id = UUID(sys.argv[1])
    pool = await init_db_pool()
    try:
        res = await perform_customer_deletion(pool, customer_id)
        if res.get("found"):
            print(f"Customer {customer_id} deleted successfully.")
            print("Deleted records count:", res.get("deleted_records"))
        else:
            print(f"Customer {customer_id} not found.")
    finally:
        await close_db_pool()


if __name__ == "__main__":
    asyncio.run(main())
