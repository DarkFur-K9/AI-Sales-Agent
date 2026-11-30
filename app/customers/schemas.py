"""Pydantic schemas for Customer Memory and Preferences."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID
from pydantic import BaseModel, Field


class BudgetRange(BaseModel):
    min: Optional[float] = None
    max: Optional[float] = None
    unit: str = "Lakhs"


class CustomerContext(BaseModel):
    """Compact structured context assembled for LLM prompt."""
    customer_id: UUID
    phone_number: str
    name: Optional[str] = None
    preferred_language: str = "English"
    customer_segment: str = "Residential"
    lead_stage: str = "New"
    budget: Optional[Dict[str, Any]] = None
    preferred_locations: List[str] = Field(default_factory=list)
    bhk_preference: Optional[str] = None
    property_purpose: Optional[str] = None
    buying_timeline: Optional[str] = None
    active_shortlist: List[str] = Field(default_factory=list)
    previous_preferences: List[Dict[str, Any]] = Field(default_factory=list)
    ai_summary: Optional[str] = None
    recent_messages: List[Dict[str, str]] = Field(default_factory=list)


class UpdateProfileRequest(BaseModel):
    name: Optional[str] = None
    preferred_language: Optional[str] = None
    customer_segment: Optional[str] = None
    budget_min_lakhs: Optional[float] = None
    budget_max_lakhs: Optional[float] = None
    preferred_locations: Optional[List[str]] = None
    bhk_preference: Optional[str] = None
    property_purpose: Optional[str] = None
    buying_timeline: Optional[str] = None
    lifestyle_requirements: Optional[List[str]] = None
