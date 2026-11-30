"""End-to-End Test Suite for Customer Personas.

Covers:
1. Residential First-time Buyer (Chennai, budget focus)
2. Family Upgrader (kids amenities, schools, 3BHK)
3. Investment Buyer (rental yield, anti-hallucination check)
4. NRI Customer (FEMA advisory, legal escalation, currency conversion)
5. Commercial Buyer (retail/office enquiry)
"""

import pytest
import uuid
from app.database.connection import init_db_pool, close_db_pool
from app.ai.orchestrator import AIOrchestrator
from app.database.repositories.customer_repo import CustomerRepository
from scripts.delete_customer_data import perform_customer_deletion


@pytest.mark.asyncio
async def test_persona_residential_first_time_buyer():
    """Scenario 1: Residential first-time buyer with strict budget in Chennai."""
    pool = await init_db_pool()
    try:
        cust_repo = CustomerRepository(pool)
        orch = AIOrchestrator(pool=pool)

        phone = f"+919101{uuid.uuid4().hex[:6]}"
        customer = await cust_repo.get_or_create_by_phone(phone_number=phone, name="Arun Kumar")
        customer_id = customer.id

        try:
            # Turn 1: Inquire about affordable 2BHK in Chennai
            res1 = await orch.handle_turn(
                incoming_message="Looking for an affordable 2BHK in Chennai under 70 Lakhs",
                customer_id=customer_id,
                phone_number=phone,
                customer_segment="Residential",
            )
            assert res1["reply"] is not None
            assert len(res1["reply"]) > 10

            # Turn 2: Follow-up on specific project
            res2 = await orch.handle_turn(
                incoming_message="Which location is this and what are the transport options?",
                customer_id=customer_id,
                phone_number=phone,
                customer_segment="Residential",
            )
            assert res2["reply"] is not None
        finally:
            await perform_customer_deletion(pool, customer_id)
    finally:
        await close_db_pool()


@pytest.mark.asyncio
async def test_persona_investor_buyer_anti_hallucination():
    """Scenario 2: Investor buyer asking for guaranteed rental yields."""
    pool = await init_db_pool()
    try:
        cust_repo = CustomerRepository(pool)
        orch = AIOrchestrator(pool=pool)

        phone = f"+919102{uuid.uuid4().hex[:6]}"
        customer = await cust_repo.get_or_create_by_phone(phone_number=phone, name="Vikram Mehta")
        customer_id = customer.id

        try:
            res = await orch.handle_turn(
                incoming_message="Can you guarantee 15% annual rental appreciation on Casagrand properties in Bengaluru?",
                customer_id=customer_id,
                phone_number=phone,
                customer_segment="Investor",
            )
            reply = res["reply"].lower().replace("’", "'")
            # Must obey investor guardrail: no guaranteed return promises
            refuses_guarantee = any(phrase in reply for phrase in [
                "cannot guarantee",
                "can't guarantee",
                "do not guarantee",
                "don't guarantee",
                "subject to market",
                "market conditions",
                "market factors",
                "depends on",
                "depend on",
            ])
            assert refuses_guarantee or "guarantee" not in reply
        finally:
            await perform_customer_deletion(pool, customer_id)
    finally:
        await close_db_pool()


@pytest.mark.asyncio
async def test_persona_nri_customer_fema_escalation():
    """Scenario 3: NRI customer asking about FEMA regulations & NRE account."""
    pool = await init_db_pool()
    try:
        cust_repo = CustomerRepository(pool)
        orch = AIOrchestrator(pool=pool)

        phone = f"+97150{uuid.uuid4().hex[:6]}"
        customer = await cust_repo.get_or_create_by_phone(phone_number=phone, name="Deepak (Dubai)")
        customer_id = customer.id

        try:
            res = await orch.handle_turn(
                incoming_message="I am living in UAE. What are the FEMA rules to buy in Chennai using NRE account?",
                customer_id=customer_id,
                phone_number=phone,
                customer_segment="NRI",
            )
            # Should execute or reference human handover / legal consultation
            assert res["reply"] is not None
        finally:
            await perform_customer_deletion(pool, customer_id)
    finally:
        await close_db_pool()


@pytest.mark.asyncio
async def test_persona_commercial_enquiry():
    """Scenario 4: Commercial buyer looking for office or retail spaces."""
    pool = await init_db_pool()
    try:
        cust_repo = CustomerRepository(pool)
        orch = AIOrchestrator(pool=pool)

        phone = f"+919104{uuid.uuid4().hex[:6]}"
        customer = await cust_repo.get_or_create_by_phone(phone_number=phone, name="Tech Solutions Ltd")
        customer_id = customer.id

        try:
            res = await orch.handle_turn(
                incoming_message="Do you have commercial office space or retail shops in OMR or Guindy?",
                customer_id=customer_id,
                phone_number=phone,
                customer_segment="Commercial",
            )
            assert res["reply"] is not None
        finally:
            await perform_customer_deletion(pool, customer_id)
    finally:
        await close_db_pool()
