"""Integration tests for Phase 8: Lead Lifecycle, Qualification, and Journey Tools."""

import pytest
from uuid import uuid4
from app.ai.tools.executor import ToolExecutor
from app.customers.service import CustomerService
from app.database.connection import close_db_pool, init_db_pool
from app.database.repositories.lead_repo import LeadRepository
from app.leads.service import LeadService


@pytest.mark.asyncio
async def test_lead_lifecycle_progression_and_audit():
    """Verify lead progresses through 10-stage lifecycle with atomic audit logging."""
    pool = await init_db_pool()
    try:
        cust_service = CustomerService(pool=pool)
        lead_service = LeadService(pool=pool)
        lead_repo = LeadRepository(pool=pool)

        test_phone = f"+9188{uuid4().hex[:8]}"
        customer = await cust_service.get_or_create_customer(phone_number=test_phone, name="Ganesh")

        # Initial state is New
        stage = await lead_service.get_current_stage(customer.id)
        assert stage == "New"

        # 1. Customer asks about pricing -> Interested
        new_stage, _ = await lead_service.evaluate_and_progress_lead(
            customer_id=customer.id,
            incoming_message="What is the price of 2BHK in OMR?",
            message_count=1,
        )
        assert new_stage == "Interested"

        # 2. Update customer preferences to achieve high qualification score
        await cust_service.update_preferences_with_evolution(customer.id, {
            "budget_min_lakhs": 65.0,
            "budget_max_lakhs": 90.0,
            "bhk_preference": "3BHK",
            "preferred_locations": ["OMR", "Perumbakkam"],
            "buying_timeline": "Immediate (within 1 month)",
        })

        # 3. Evaluate lead -> Qualified (score >= 60)
        qualified_stage, scores = await lead_service.evaluate_and_progress_lead(
            customer_id=customer.id,
            incoming_message="I'd love to visit the site this weekend.",
            message_count=4,
        )
        assert qualified_stage == "Qualified"
        assert scores.is_qualified is True

        # 4. Customer registers booking intent -> Negotiation
        negotiation_stage, _ = await lead_service.evaluate_and_progress_lead(
            customer_id=customer.id,
            incoming_message="I am ready to book flat, what is the token advance?",
            message_count=5,
        )
        assert negotiation_stage == "Negotiation"

        # Verify full audit trail in lead_stages table
        history = await lead_repo.get_stage_history(customer.id)
        assert len(history) >= 3
        stages_logged = [h.stage for h in history]
        assert "Negotiation" in stages_logged
        assert "Qualified" in stages_logged
        assert "Interested" in stages_logged
    finally:
        await close_db_pool()


@pytest.mark.asyncio
async def test_compare_properties_and_booking_tools():
    """Verify ToolExecutor handles property comparison and booking interest registration."""
    pool = await init_db_pool()
    try:
        cust_service = CustomerService(pool=pool)
        test_phone = f"+9189{uuid4().hex[:8]}"
        customer = await cust_service.get_or_create_customer(phone_number=test_phone, name="Deepa")

        executor = ToolExecutor(pool=pool, customer_id=customer.id)

        # 1. Compare properties tool
        res_compare = await executor.execute(
            tool_name="compare_properties",
            arguments={"property_names": ["Casagrand Amor", "Casagrand Medavakkam"]},
        )
        assert "comparison" in res_compare
        assert res_compare["properties_count"] >= 1
        assert "instruction" in res_compare

        # 2. Register booking interest tool
        res_booking = await executor.execute(
            tool_name="register_booking_interest",
            arguments={
                "property_name": "Casagrand Amor",
                "preferred_bhk": "3BHK",
                "floor_preference": "5th Floor",
                "preferred_callback_time": "Today evening 5 PM",
            },
        )
        assert res_booking["status"] == "registered"
        assert res_booking["lead_stage"] == "Negotiation"

        # Verify lead stage is now Negotiation in DB
        lead_service = LeadService(pool=pool)
        current_stage = await lead_service.get_current_stage(customer.id)
        assert current_stage == "Negotiation"
    finally:
        await close_db_pool()
