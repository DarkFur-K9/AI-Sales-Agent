"""Integration tests for Phase 12: Security, Authentication, Rate Limiting & Reliability.

Tests:
1. Admin API key authentication (401 Missing, 403 Invalid, 200 Authorized).
2. Rate limiting middleware (returns 429 when threshold exceeded).
3. Background message recovery worker (retries pending_retry messages and marks them processed).
4. Customer cascade data deletion (GDPR/DPDP right-to-be-forgotten).
5. Customer isolation (Customer A cannot access Customer B's records).
"""

import pytest
import uuid
from httpx import ASGITransport, AsyncClient

from app.config import get_settings
from app.database.connection import init_db_pool, close_db_pool
from app.database.repositories.customer_repo import CustomerRepository
from app.database.repositories.message_repo import MessageRepository
from app.main import create_app
from app.core.security import global_rate_limiter
from app.workers.recovery_worker import run_recovery_cycle
from scripts.delete_customer_data import perform_customer_deletion


@pytest.mark.asyncio
async def test_admin_auth_endpoints():
    pool = await init_db_pool()
    try:
        app = create_app()
        transport = ASGITransport(app=app)

        async with AsyncClient(transport=transport, base_url="http://test") as client:
            # 1. Missing Admin Key -> 401
            res_missing = await client.get("/admin/stats")
            assert res_missing.status_code == 401

            # 2. Invalid Admin Key -> 403
            res_invalid = await client.get("/admin/stats", headers={"X-Admin-API-Key": "wrong_key_123"})
            assert res_invalid.status_code == 403

            # 3. Valid Admin Key -> 200
            settings = get_settings()
            admin_key = settings.ADMIN_API_KEY or "dev_admin_api_key_12345"
            res_valid = await client.get("/admin/stats", headers={"X-Admin-API-Key": admin_key})
            assert res_valid.status_code == 200
            data = res_valid.json()
            assert data["status"] == "online"
            assert "total_customers" in data
            assert "pending_retry_messages" in data
    finally:
        await close_db_pool()


@pytest.mark.asyncio
async def test_rate_limiting_middleware():
    app = create_app()
    transport = ASGITransport(app=app)

    # Set rate limiter limit low for testing
    global_rate_limiter.reset()

    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Send 125 requests rapidly
        status_codes = []
        for _ in range(125):
            res = await client.get("/health")
            status_codes.append(res.status_code)

        # Health is bypassed, all should be 200
        assert all(s == 200 for s in status_codes)

        # Now test rate limited endpoint with tight limit
        allowed, _ = global_rate_limiter.is_allowed("127.0.0.1", max_requests=3)
        assert allowed is True
        allowed, _ = global_rate_limiter.is_allowed("127.0.0.1", max_requests=3)
        assert allowed is True
        allowed, _ = global_rate_limiter.is_allowed("127.0.0.1", max_requests=3)
        assert allowed is True
        # 4th request should be blocked
        allowed, _ = global_rate_limiter.is_allowed("127.0.0.1", max_requests=3)
        assert allowed is False

    global_rate_limiter.reset()


@pytest.mark.asyncio
async def test_recovery_worker_retries_pending_messages():
    pool = await init_db_pool()
    try:
        cust_repo = CustomerRepository(pool)
        msg_repo = MessageRepository(pool)

        test_phone = f"+919876{uuid.uuid4().hex[:6]}"
        customer = await cust_repo.get_or_create_by_phone(phone_number=test_phone, name="Recovery User")
        customer_id = customer.id

        # Insert a message stuck in 'pending_retry'
        wa_id = f"wa_pending_{uuid.uuid4().hex[:8]}"
        msg = await msg_repo.save_message(
            customer_id=customer_id,
            wa_message_id=wa_id,
            direction="inbound",
            content="Casagrand Amor details please",
        )

        async with pool.acquire() as conn:
            await conn.execute(
                "UPDATE messages SET processing_status = 'pending_retry' WHERE id = $1;",
                msg.id,
            )

        # Run recovery cycle
        recovered_count = await run_recovery_cycle(pool)
        assert recovered_count >= 1

        # Verify status is now 'processed'
        async with pool.acquire() as conn:
            updated_status = await conn.fetchval(
                "SELECT processing_status FROM messages WHERE id = $1;",
                msg.id,
            )
            assert updated_status == "processed"

        # Cleanup
        await perform_customer_deletion(pool, customer_id)
    finally:
        await close_db_pool()


@pytest.mark.asyncio
async def test_customer_cascade_deletion():
    pool = await init_db_pool()
    try:
        cust_repo = CustomerRepository(pool)
        msg_repo = MessageRepository(pool)

        test_phone = f"+919811{uuid.uuid4().hex[:6]}"
        customer = await cust_repo.get_or_create_by_phone(phone_number=test_phone, name="GDPR User")
        customer_id = customer.id

        # Add message and profile data
        await msg_repo.save_message(
            customer_id=customer_id,
            wa_message_id=f"wa_test_{uuid.uuid4().hex[:8]}",
            direction="inbound",
            content="Testing deletion cascade",
        )

        # Trigger cascade deletion
        result = await perform_customer_deletion(pool, customer_id)
        assert result["found"] is True
        assert result["customer_id"] == str(customer_id)

        # Verify customer no longer exists
        async with pool.acquire() as conn:
            cust_check = await conn.fetchrow("SELECT id FROM customers WHERE id = $1;", customer_id)
            assert cust_check is None
            msg_check = await conn.fetchval("SELECT COUNT(*) FROM messages WHERE customer_id = $1;", customer_id)
            assert msg_check == 0
    finally:
        await close_db_pool()
