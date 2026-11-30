"""Admin management API routes protected by X-Admin-API-Key.

Provides:
- GET /admin/stats: Real-time operational metrics (customers, messages, pending_retries, handovers)
- POST /admin/retry-pending: Triggers immediate recovery of messages stuck in pending_retry
- DELETE /admin/customers/{customer_id}: Triggers complete cascade deletion of customer records (GDPR/DPDP)
"""

import logging
from typing import Any, Dict
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.security import verify_admin_api_key
from app.database.connection import get_db_pool

logger = logging.getLogger("casagrand.api.admin")

router = APIRouter(
    prefix="/admin",
    tags=["Admin & Security"],
    dependencies=[Depends(verify_admin_api_key)],
)


@router.get("/stats", response_model=Dict[str, Any])
async def get_admin_stats():
    """Retrieve operational health, message counts, and pending recovery metrics."""
    pool = get_db_pool()
    if not pool:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database pool not available",
        )

    async with pool.acquire() as conn:
        customer_count = await conn.fetchval("SELECT COUNT(*) FROM customers;")
        message_count = await conn.fetchval("SELECT COUNT(*) FROM messages;")
        pending_retries = await conn.fetchval(
            "SELECT COUNT(*) FROM messages WHERE processing_status = 'pending_retry';"
        )
        active_handovers = await conn.fetchval(
            "SELECT COUNT(*) FROM handover_requests WHERE status IN ('pending', 'assigned');"
        )
        total_appointments = await conn.fetchval("SELECT COUNT(*) FROM appointments;")

    return {
        "status": "online",
        "total_customers": customer_count,
        "total_messages": message_count,
        "pending_retry_messages": pending_retries,
        "active_handover_requests": active_handovers,
        "total_appointments": total_appointments,
    }


@router.post("/retry-pending", response_model=Dict[str, Any])
async def trigger_pending_recovery():
    """Trigger background recovery cycle for messages in pending_retry."""
    from app.workers.recovery_worker import run_recovery_cycle

    pool = get_db_pool()
    if not pool:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database pool not available",
        )

    recovered = await run_recovery_cycle(pool)
    return {
        "success": True,
        "recovered_count": recovered,
        "message": f"Processed recovery cycle for {recovered} message(s).",
    }


@router.delete("/customers/{customer_id}", response_model=Dict[str, Any])
async def delete_customer_data(customer_id: UUID):
    """Permanently delete customer and all associated records (profiles, messages, visits, shortlists).

    Fulfills GDPR / DPDP right-to-be-forgotten requirement (Edge Case 14.2).
    """
    from scripts.delete_customer_data import perform_customer_deletion

    pool = get_db_pool()
    if not pool:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database pool not available",
        )

    result = await perform_customer_deletion(pool, customer_id)
    if not result.get("found"):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Customer with ID {customer_id} not found",
        )

    return {
        "success": True,
        "customer_id": str(customer_id),
        "deleted_records": result.get("deleted_records"),
        "message": "Customer data and associated history permanently deleted.",
    }
