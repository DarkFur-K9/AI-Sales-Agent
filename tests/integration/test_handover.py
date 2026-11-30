"""Integration tests for Phase 11: Human Handover and Exception Escalation.

Tests:
1. Detection of handover triggers (explicit request, negotiation, complaint, legal/NRI, post-purchase).
2. Duplicate handover request handling (Edge Case 12.3: does not spam active handovers, returns friendly pending message).
3. Database persistence of handover_requests with context summary, snapshot, and simulated executive.
4. ToolExecutor calling request_human_handover and returning honest, non-impersonating message.
5. Post-purchase account enquiry escalation vs general knowledge.
"""

import pytest
import uuid
from app.database.connection import init_db_pool, close_db_pool
from app.database.repositories.customer_repo import CustomerRepository
from app.handover.service import HandoverService
from app.handover.schemas import HandoverType
from app.ai.tools.executor import ToolExecutor


@pytest.mark.asyncio
async def test_detect_handover_triggers():
    service = HandoverService(pool=None)

    # 1. Explicit request
    assert service.detect_handover_trigger("Can I talk to a real person please?") == HandoverType.HUMAN_REQUEST
    assert service.detect_handover_trigger("Please call me tomorrow morning") == HandoverType.HUMAN_REQUEST

    # 2. Commercial negotiation / discount
    assert service.detect_handover_trigger("Can I get a 10% discount on Casagrand Primrose?") == HandoverType.NEGOTIATION
    assert service.detect_handover_trigger("What is your best price final offer?") == HandoverType.NEGOTIATION

    # 3. Complaints
    assert service.detect_handover_trigger("This is terrible service, I will complain to consumer court") == HandoverType.COMPLAINT
    assert service.detect_handover_trigger("You cheated me on the booking amount!") == HandoverType.COMPLAINT

    # 4. NRI Legal / FEMA
    assert service.detect_handover_trigger("What are the FEMA rules for NRE account property purchase?") == HandoverType.LEGAL_NRI

    # 5. Post-purchase account queries
    assert service.detect_handover_trigger("Where is my payment receipt and allotment letter?") == HandoverType.POST_PURCHASE

    # 6. Normal inquiry (No handover)
    assert service.detect_handover_trigger("Tell me about 3BHK in OMR Chennai under 1 Crore") is None


@pytest.mark.asyncio
async def test_handover_persistence_and_duplicate_handling():
    pool = await init_db_pool()
    try:
        cust_repo = CustomerRepository(pool)
        service = HandoverService(pool)

        # Create test customer using get_or_create_by_phone
        test_phone = f"+919988{uuid.uuid4().hex[:6]}"
        customer = await cust_repo.get_or_create_by_phone(phone_number=test_phone, name="Handover Test User")
        customer_id = customer.id

        try:
            # First handover request: Discount negotiation
            res1 = await service.process_handover(
                customer_id=customer_id,
                handover_type=HandoverType.NEGOTIATION,
                reason="Customer asking for 10% discount on Casagrand Tudor",
                urgency="high",
            )

            assert res1.success is True
            assert res1.is_duplicate is False
            assert res1.is_simulated is True
            assert res1.handover_id is not None
            assert "discount discussions are handled directly by our sales management team" in res1.message
            assert res1.assigned_executive is not None

            # Verify DB persistence
            async with pool.acquire() as conn:
                row = await conn.fetchrow("SELECT * FROM handover_requests WHERE id = $1;", res1.handover_id)
                assert row is not None
                assert row["handover_type"] == "negotiation"
                assert row["status"] == "pending"
                assert row["is_simulated"] is True
                assert "Casagrand Tudor" in row["context_summary"]

            # Duplicate handover request (Edge Case 12.3)
            res2 = await service.process_handover(
                customer_id=customer_id,
                handover_type=HandoverType.NEGOTIATION,
                reason="Repeated discount demand",
                urgency="high",
            )

            assert res2.success is True
            assert res2.is_duplicate is True
            assert res2.handover_id == res1.handover_id
            assert "already been recorded and is currently in our queue" in res2.message

        finally:
            # Cleanup
            async with pool.acquire() as conn:
                await conn.execute("DELETE FROM handover_requests WHERE customer_id = $1;", customer_id)
                await conn.execute("DELETE FROM customer_profiles WHERE customer_id = $1;", customer_id)
                await conn.execute("DELETE FROM customers WHERE id = $1;", customer_id)
    finally:
        await close_db_pool()


@pytest.mark.asyncio
async def test_tool_executor_request_human_handover():
    pool = await init_db_pool()
    try:
        cust_repo = CustomerRepository(pool)

        test_phone = f"+919977{uuid.uuid4().hex[:6]}"
        customer = await cust_repo.get_or_create_by_phone(phone_number=test_phone, name="Escalation User")
        customer_id = customer.id

        try:
            executor = ToolExecutor(pool=pool, customer_id=customer_id)
            result = await executor.execute(
                "request_human_handover",
                {"reason": "Customer demands to speak to an agent immediately about site visit issues", "urgency": "high"}
            )

            assert result["status"] == "pending"
            assert result["is_simulated"] is True
            assert (
                "A Casagrand sales consultant" in result["message"]
                or "logged your request" in result["message"]
                or "escalated this issue" in result["message"]
            )

            # Verify record in database
            async with pool.acquire() as conn:
                row = await conn.fetchrow(
                    "SELECT * FROM handover_requests WHERE customer_id = $1 ORDER BY created_at DESC LIMIT 1;",
                    customer_id,
                )
                assert row is not None
                assert row["handover_type"] in ["human_request", "complaint"]
                assert row["is_simulated"] is True

        finally:
            async with pool.acquire() as conn:
                await conn.execute("DELETE FROM handover_requests WHERE customer_id = $1;", customer_id)
                await conn.execute("DELETE FROM customer_profiles WHERE customer_id = $1;", customer_id)
                await conn.execute("DELETE FROM customers WHERE id = $1;", customer_id)
    finally:
        await close_db_pool()
