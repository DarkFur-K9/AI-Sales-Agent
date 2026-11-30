"""Pydantic schemas for property discovery, queries, and search results."""

from typing import Any, Dict, List, Optional
from uuid import UUID
from pydantic import BaseModel, Field


class PropertyFilterRequest(BaseModel):
    """Structured property filter criteria."""
    city: Optional[str] = None
    min_budget_lakhs: Optional[float] = None
    max_budget_lakhs: Optional[float] = None
    bhk: Optional[str] = None
    category: Optional[str] = "Residential"
    project_status: Optional[str] = None
    amenities: Optional[List[str]] = Field(default_factory=list)
    semantic_query: Optional[str] = None
    customer_segment: Optional[str] = "Residential"
    limit: int = 5


class PropertyMatchScore(BaseModel):
    """Detailed score breakdown for a property recommendation."""
    total_score: float
    budget_fit: float
    location_fit: float
    config_fit: float
    amenity_fit: float
    lifestyle_fit: float
    match_reasons: List[str]
    trade_offs: List[str]


class PropertyRecommendation(BaseModel):
    """Ranked property recommendation with explanation."""
    property_id: UUID
    project_name: str
    city: str
    location: str
    category: str
    project_status: str
    bhk_configs: List[str]
    description: Optional[str] = None
    pricing: Dict[str, Any]
    pricing_verified: bool
    source_url: Optional[str] = None
    scores: PropertyMatchScore
