"""Pydantic schemas for Lead Qualification, Lifecycle Stages, and Journey Tools."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID
from pydantic import BaseModel, Field


class QualificationScores(BaseModel):
    """Detailed breakdown of lead qualification score."""
    total_score: int = Field(ge=0, le=100)
    is_qualified: bool
    budget_clarity: int = Field(ge=0, le=20)
    location_preference: int = Field(ge=0, le=20)
    config_preference: int = Field(ge=0, le=15)
    timeline_clarity: int = Field(ge=0, le=15)
    engagement_level: int = Field(ge=0, le=15)
    visit_readiness: int = Field(ge=0, le=15)
    explanation: List[str] = Field(default_factory=list)


class LeadStageTransitionRequest(BaseModel):
    """Request to transition a lead to a new lifecycle stage."""
    customer_id: UUID
    target_stage: str
    trigger_reason: str
    scores: Optional[QualificationScores] = None


class PropertyComparisonItem(BaseModel):
    """Side-by-side comparison record for a single property."""
    property_id: str
    project_name: str
    city: str
    location: str
    bhk_configs: List[str]
    pricing: Dict[str, Any]
    possession_date: Optional[str] = None
    key_amenities: List[str] = Field(default_factory=list)
    advantages: List[str] = Field(default_factory=list)
    trade_offs: List[str] = Field(default_factory=list)
    source_url: str


class PropertyComparisonResponse(BaseModel):
    """Structured multi-property comparison matrix."""
    compared_properties: List[PropertyComparisonItem]
    comparison_summary: str
    neutral_advice: str


class BookingInterestRequest(BaseModel):
    """Customer registration of serious purchase/booking intent."""
    customer_id: UUID
    property_name: str
    preferred_bhk: Optional[str] = None
    floor_preference: Optional[str] = None
    budget_confirmed: Optional[float] = None
    preferred_callback_time: Optional[str] = None
    notes: Optional[str] = None
