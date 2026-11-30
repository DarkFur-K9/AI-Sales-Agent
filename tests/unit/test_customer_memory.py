"""Integration tests for Phase 6 Customer Memory, Preference Evolution, and Isolation."""

import pytest
from uuid import uuid4
from app.ai.memory import ContextAssembler
from app.customers.schemas import CustomerContext
from app.customers.service import CustomerService


def test_customer_context_formatting():
    """Verify CustomerContext formats cleanly into a compact prompt memory block."""
    ctx = CustomerContext(
        customer_id=uuid4(),
        phone_number="+919876543210",
        name="Karthik",
        preferred_language="Tamil",
        customer_segment="Residential",
        lead_stage="Interested",
        budget={"min": 50, "max": 75},
        preferred_locations=["OMR", "Perumbakkam"],
        bhk_preference="2BHK",
        buying_timeline="Within 3 months",
        active_shortlist=["Casagrand Eden", "Casagrand Tranquil"],
        previous_preferences=[{"field": "budget", "old_value": {"max": 60}}],
        ai_summary="Looking for 2BHK in OMR for family, stretched budget to 75L.",
    )

    formatted = ContextAssembler.format_context_for_prompt(ctx)
    assert "+919876543210" in formatted
    assert "Karthik" in formatted
    assert "OMR, Perumbakkam" in formatted
    assert "2BHK" in formatted
    assert "Casagrand Eden, Casagrand Tranquil" in formatted
    assert "₹50L to ₹75L" in formatted
    assert "Summary of Past Conversations" in formatted
    assert "Memory Instruction" in formatted


@pytest.mark.asyncio
async def test_customer_memory_service_graceful_without_db():
    """Verify CustomerService handles calls safely when DB pool is absent."""
    service = CustomerService(pool=None)
    profile = await service.get_profile(uuid4())
    assert profile is None

    shortlists = await service.get_active_shortlist_names(uuid4())
    assert shortlists == []
