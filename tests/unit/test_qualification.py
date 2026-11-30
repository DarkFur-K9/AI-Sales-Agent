"""Unit tests for Lead Qualification Scoring and Segment Guardrails."""

import pytest
from datetime import datetime, timezone
from uuid import uuid4
from app.ai.qualification import LeadQualifier
from app.database.models import CustomerProfile


def test_lead_qualification_scoring_full_clarity():
    """Verify lead with complete criteria scores >= 60 and qualifies."""
    profile = CustomerProfile(
        id=uuid4(),
        customer_id=uuid4(),
        budget={"min": 60.0, "max": 85.0},
        preferred_locations=["OMR", "Perumbakkam"],
        property_config={"bhk": "3BHK"},
        buying_timeline="Ready to move",
        lead_stage="Interested",
        updated_at=datetime.now(timezone.utc),
    )

    scores = LeadQualifier.evaluate_lead(
        profile=profile,
        message_count=5,
        recent_messages=["Can I visit the site this Saturday?"],
    )

    assert scores.total_score >= 80
    assert scores.is_qualified is True
    assert scores.budget_clarity == 20
    assert scores.location_preference == 20
    assert scores.config_preference == 15
    assert scores.timeline_clarity == 15
    assert scores.engagement_level == 15
    assert scores.visit_readiness == 15


def test_lead_qualification_partial_and_unqualified():
    """Verify lead with only partial info remains below threshold."""
    profile = CustomerProfile(
        id=uuid4(),
        customer_id=uuid4(),
        budget={"min": 50.0},
        preferred_locations=[],
        property_config={},
        buying_timeline="",
        lead_stage="New",
        updated_at=datetime.now(timezone.utc),
    )

    scores = LeadQualifier.evaluate_lead(
        profile=profile,
        message_count=1,
        recent_messages=["Hi, just checking"],
    )

    assert scores.total_score < 60
    assert scores.is_qualified is False
    assert scores.budget_clarity == 12
    assert scores.location_preference == 0
    assert scores.config_preference == 0


def test_investor_guardrail_prevents_guaranteed_roi():
    """Verify investor guardrail detects and rejects guaranteed ROI promises."""
    # Violating texts
    valid1, err1 = LeadQualifier.validate_segment_guardrails(
        customer_segment="Investor",
        message_content="This project guarantees 18% ROI in 2 years.",
    )
    assert valid1 is False
    assert "Investor guardrail violation" in err1

    valid2, err2 = LeadQualifier.validate_segment_guardrails(
        customer_segment="Investor",
        message_content="We provide assured returns on commercial leases.",
    )
    assert valid2 is False
    assert "Investor guardrail violation" in err2

    # Compliant factual text
    valid3, err3 = LeadQualifier.validate_segment_guardrails(
        customer_segment="Investor",
        message_content="Historical rental yields in OMR average 4.5% to 5.2% based on recent registrations.",
    )
    assert valid3 is True
    assert err3 is None
