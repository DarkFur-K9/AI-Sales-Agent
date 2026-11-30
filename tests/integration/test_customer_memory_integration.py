"""Integration tests for Phase 6 Customer Memory, Preference Evolution, and Isolation."""

import pytest
from uuid import uuid4
from app.ai.memory import ContextAssembler
from app.customers.schemas import CustomerContext
from app.customers.service import CustomerService
from app.database.connection import get_db_pool, init_db_pool, close_db_pool
from app.database.repositories.customer_repo import CustomerRepository
from app.database.repositories.lead_repo import ShortlistRepository
from app.database.repositories.message_repo import MessageRepository


@pytest.mark.asyncio
async def test_customer_creation_and_retrieval():
    """Verify customer creation by phone and automatic profile initialization in DB."""
    pool = await init_db_pool()
    try:
        service = CustomerService(pool=pool)
        test_phone = f"+9199{uuid4().hex[:8]}"

        # First retrieval should create customer and matching profile
        customer = await service.get_or_create_customer(phone_number=test_phone, name="Ramesh Kumar")
        assert customer is not None
        assert customer.phone_number == test_phone
        assert customer.name == "Ramesh Kumar"

        # Profile must exist
        profile = await service.get_profile(customer.id)
        assert profile is not None
        assert profile.customer_id == customer.id
        assert profile.lead_stage == "New"

        # Re-fetch with same phone should return identical customer record
        same_customer = await service.get_or_create_customer(phone_number=test_phone)
        assert same_customer.id == customer.id
    finally:
        await close_db_pool()


@pytest.mark.asyncio
async def test_preference_evolution_tracking():
    """Verify that when customer preferences evolve, previous preferences are archived."""
    pool = await init_db_pool()
    try:
        service = CustomerService(pool=pool)
        test_phone = f"+9198{uuid4().hex[:8]}"

        customer = await service.get_or_create_customer(phone_number=test_phone, name="Ananya")

        # Initial preferences: 2BHK in OMR, budget 50-65L
        initial_prefs = {
            "budget_min_lakhs": 50.0,
            "budget_max_lakhs": 65.0,
            "bhk_preference": "2BHK",
            "preferred_locations": ["OMR"],
            "buying_timeline": "Immediate",
        }
        updated = await service.update_preferences_with_evolution(customer.id, initial_prefs)
        assert updated is not None
        assert updated.property_config.get("bhk") == "2BHK"
        assert updated.budget.get("max") == 65.0

        # Evolve preferences: Upgrades to 3BHK, budget 85-110L in Perumbakkam
        evolved_prefs = {
            "budget_min_lakhs": 85.0,
            "budget_max_lakhs": 110.0,
            "bhk_preference": "3BHK",
            "preferred_locations": ["Perumbakkam"],
        }
        updated_again = await service.update_preferences_with_evolution(customer.id, evolved_prefs)
        assert updated_again is not None
        assert updated_again.property_config.get("bhk") == "3BHK"
        assert updated_again.budget.get("min") == 85.0
        assert updated_again.budget.get("max") == 110.0
        assert updated_again.preferred_locations == ["Perumbakkam"]

        # Verify previous_preferences archive captured the evolution
        history = updated_again.previous_preferences
        assert len(history) >= 2  # Captured budget change and bhk change
        bhk_changes = [h for h in history if h.get("field") == "bhk_preference"]
        assert len(bhk_changes) > 0
        assert bhk_changes[0]["old_value"] == "2BHK"
    finally:
        await close_db_pool()


@pytest.mark.asyncio
async def test_shortlist_and_context_assembler():
    """Verify ContextAssembler compiles profile, shortlists, and messages with strict isolation."""
    pool = await init_db_pool()
    try:
        service = CustomerService(pool=pool)
        assembler = ContextAssembler(pool=pool)
        msg_repo = MessageRepository(pool=pool)

        test_phone_a = f"+9191{uuid4().hex[:8]}"
        test_phone_b = f"+9192{uuid4().hex[:8]}"

        cust_a = await service.get_or_create_customer(phone_number=test_phone_a, name="Customer A")
        cust_b = await service.get_or_create_customer(phone_number=test_phone_b, name="Customer B")

        # Set Customer A preferences and shortlist
        await service.update_preferences_with_evolution(cust_a.id, {
            "budget_max_lakhs": 95.0,
            "bhk_preference": "3BHK",
            "preferred_locations": ["Medavakkam"],
        })

        # Find any property to shortlist for A
        async with pool.acquire() as conn:
            prop_row = await conn.fetchrow("SELECT id, project_name FROM properties LIMIT 1;")
            if prop_row:
                prop_id = prop_row["id"]
                project_name = prop_row["project_name"]
                await service.add_property_to_shortlist(cust_a.id, prop_id, reason="Loved clubhouse")

        # Add recent messages for Customer A
        await msg_repo.save_message(
            customer_id=cust_a.id,
            wa_message_id=f"test_msg_{uuid4()}",
            direction="inbound",
            content="Looking for 3BHK near IT corridor.",
        )
        await msg_repo.save_message(
            customer_id=cust_a.id,
            wa_message_id=f"test_msg_{uuid4()}",
            direction="outbound",
            content="Casagrand Medavakkam offers 3BHK starting at 90L.",
        )

        # Assemble Context for Customer A
        context_a = await assembler.assemble_context(cust_a.id, test_phone_a)
        assert context_a.customer_id == cust_a.id
        assert context_a.bhk_preference == "3BHK"
        assert len(context_a.recent_messages) == 2
        if prop_row:
            assert project_name in context_a.active_shortlist

        # Assemble Context for Customer B - Verify ZERO LEAKAGE
        context_b = await assembler.assemble_context(cust_b.id, test_phone_b)
        assert context_b.customer_id == cust_b.id
        assert context_b.bhk_preference is None
        assert len(context_b.recent_messages) == 0
        assert context_b.active_shortlist == []
        assert context_b.preferred_locations == []
    finally:
        await close_db_pool()
