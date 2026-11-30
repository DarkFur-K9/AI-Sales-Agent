"""Pydantic schemas for Human Handover and Exception Escalation.

Follows Specification §4.12, §4.13, and Edge Cases §12.
"""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class HandoverType(str, Enum):
    HUMAN_REQUEST = "human_request"
    NEGOTIATION = "negotiation"
    COMPLAINT = "complaint"
    LEGAL_NRI = "legal_nri"
    SITE_VISIT = "site_visit"
    POST_PURCHASE = "post_purchase"
    LOW_CONFIDENCE = "low_confidence"


class HandoverStatus(str, Enum):
    PENDING = "pending"
    ASSIGNED = "assigned"
    RESOLVED = "resolved"


class HandoverCreate(BaseModel):
    customer_id: UUID
    handover_type: HandoverType
    reason: Optional[str] = None
    urgency: str = Field(default="medium", description="low, medium, high")
    context_summary: Optional[str] = None
    customer_snapshot: Dict[str, Any] = Field(default_factory=dict)
    assigned_executive: Optional[str] = None
    is_simulated: bool = True


class HandoverRecord(BaseModel):
    id: UUID
    customer_id: UUID
    handover_type: str
    status: str
    reason: Optional[str] = None
    context_summary: Optional[str] = None
    customer_snapshot: Dict[str, Any] = Field(default_factory=dict)
    assigned_executive: Optional[str] = None
    is_simulated: bool = True
    created_at: datetime
    resolved_at: Optional[datetime] = None


class HandoverResponse(BaseModel):
    success: bool
    handover_id: Optional[UUID] = None
    status: str
    is_simulated: bool = True
    message: str
    assigned_executive: Optional[str] = None
    is_duplicate: bool = False
