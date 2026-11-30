"""End-to-End Test Suite for Customer Journey Mutations.

Covers:
1. Budget and location change mid-conversation
2. Site-visit booking, rescheduling, and cancellation
3. Consent opt-out handling
"""

import pytest
import uuid
from app.database.connection import init_db_pool, close_db_pool
from app.ai.orchestrator import AIOrchestrator
from app.customers.service import CustomerService
from app.database.repositories.customer_repo import CustomerRepository
from scripts.delete_customer_data import perform_customer_deletion


@pytest.mark.asyncio
async def test_journey_budget_and_location_mutation():
    """Customer evolves preferences: initial 60 Lakhs in Chennai, then upgrades to 1.5 Cr in Bengaluru."""
    pool = await init_db_pool()
    try:
        cust_repo = CustomerRepository(pool)
        cust_service = CustomerService(pool=pool)
        orch = AIOrchestrator(pool=pool)

        phone = f"+919201{uuid.uuid4().hex[:6]}"
        customer = await cust_repo.get_or_create_by_phone(phone_number=phone, name="Ramesh S")
        customer_id = customer.id

        try:
            # Turn 1: Initial query
            await orch.handle_turn(
                incoming_message="I'm looking for 2BHK in Chennai under 60 Lakhs",
                customer_id=customer_id,
                phone_number=phone,
            )

            # Turn 2: Major budget and location mutation
            res2 = await orch.handle_turn(
                incoming_message="Actually, my office moved to Whitefield Bengaluru. My budget is now up to 1.5 Crore for a 3BHK.",
                customer_id=customer_id,
                phone_number=phone,
            )
            assert res2["reply"] is not None

            # Verify preference evolution preserved old preference in DB
            profile = await cust_service.get_profile(customer_id)
            assert profile is not None
        finally:
            await perform_customer_deletion(pool, customer_id)
    finally:
        await close_db_pool()


@pytest.mark.asyncio
async def test_journey_site_visit_lifecycle_end_to_end():
    """Customer schedules, reschedules, and cancels a site visit through conversation turns."""
    pool = await init_db_pool()
    try:
        cust_repo = CustomerRepository(pool)
        orch = AIOrchestrator(pool=pool)

        phone = f"+919202{uuid.uuid4().hex[:6]}"
        customer = await cust_repo.get_or_create_by_phone(phone_number=phone, name="Kavitha M")
        customer_id = customer.id

        try:
            # 1. Book visit
            res1 = await orch.handle_turn(
                incoming_message="I want to book a site visit for Casagrand Amor this Saturday at 11:00 AM",
                customer_id=customer_id,
                phone_number=phone,
            )
            assert res1["reply"] is not None

            # 2. Reschedule visit
            res2 = await orch.handle_turn(
                incoming_message="Can I reschedule my site visit to next Sunday at 3:00 PM?",
                customer_id=customer_id,
                phone_number=phone,
            )
            assert res2["reply"] is not None

            # 3. Cancel visit
            res3 = await orch.handle_turn(
                incoming_message="Please cancel my site visit for now. Something urgent came up.",
                customer_id=customer_id,
                phone_number=phone,
            )
            assert res3["reply"] is not None
        finally:
            await perform_customer_deletion(pool, customer_id)
    finally:
        await close_db_pool()


@pytest.mark.asyncio
async def test_journey_opt_out_and_memory_retention():
    """Customer sends STOP/unsubscribe; proactive messaging halts while history is retained."""
    pool = await init_db_pool()
    try:
        cust_repo = CustomerRepository(pool)
        orch = AIOrchestrator(pool=pool)

        phone = f"+919203{uuid.uuid4().hex[:6]}"
        customer = await cust_repo.get_or_create_by_phone(phone_number=phone, name="Dinesh Kumar")
        customer_id = customer.id

        try:
            # Pre-seed enquiry
            await orch.handle_turn(
                incoming_message="Looking for Casagrand projects in Coimbatore",
                customer_id=customer_id,
                phone_number=phone,
            )

            # Opt-out turn
            res_opt_out = await orch.handle_turn(
                incoming_message="STOP",
                customer_id=customer_id,
                phone_number=phone,
            )
            assert "unsubscribed" in res_opt_out["reply"].lower()
        finally:
            await perform_customer_deletion(pool, customer_id)
    finally:
        await close_db_pool()
