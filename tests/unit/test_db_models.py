"""Unit tests for database models, repository queries, and customer isolation."""

import pytest
from uuid import uuid4
from datetime import datetime, timezone
from app.database.models import Customer, CustomerProfile, Property, Shortlist, Message


def test_customer_model_instantiation():
    """Verify Customer model validation."""
    now = datetime.now(timezone.utc)
    customer_id = uuid4()
    customer = Customer(
        id=customer_id,
        phone_number="+919876543210",
        name="John Doe",
        preferred_language="Tamil",
        customer_segment="Residential",
        first_contact_at=now,
        last_contact_at=now,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    assert customer.phone_number == "+919876543210"
    assert customer.preferred_language == "Tamil"


def test_customer_profile_model_instantiation():
    """Verify CustomerProfile model and defaults."""
    now = datetime.now(timezone.utc)
    profile = CustomerProfile(
        id=uuid4(),
        customer_id=uuid4(),
        budget={"min": 5000000, "max": 8000000},
        preferred_locations=["OMR", "Perumbakkam"],
        property_config={"bhk": ["2BHK", "3BHK"]},
        lead_stage="Exploring",
        updated_at=now,
    )
    assert profile.lead_stage == "Exploring"
    assert "OMR" in profile.preferred_locations
    assert profile.budget["max"] == 8000000


def test_property_model_pricing_defaults():
    """Verify Property model enforces pricing_verified default False."""
    now = datetime.now(timezone.utc)
    prop = Property(
        id=uuid4(),
        project_name="Casagrand Eden",
        city="Chennai",
        location="OMR",
        category="Residential",
        project_status="ongoing",
        bhk_configs=["2BHK", "3BHK"],
        last_verified_at=now,
        created_at=now,
        updated_at=now,
    )
    assert prop.pricing_verified is False
    assert prop.project_status == "ongoing"
