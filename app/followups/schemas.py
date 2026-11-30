"""Pydantic schemas for Follow-up Engine and Rules."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID
from pydantic import BaseModel, Field


class FollowUpRule(BaseModel):
    """Configuration definition for automated follow-up trigger."""
    stage: str
    delay_hours: float
    rule_name: str
    template_name: Optional[str] = None
    description: str


class ScheduleFollowUpRequest(BaseModel):
    """Request to schedule a follow-up for a customer."""
    customer_id: UUID
    follow_up_type: str
    scheduled_at: datetime
    message_content: Optional[str] = None
    template_name: Optional[str] = None


class FollowUpDispatchResult(BaseModel):
    """Result of attempting to dispatch a scheduled follow-up."""
    follow_up_id: UUID
    customer_id: UUID
    status: str  # sent, skipped, failed, cancelled
    reason: Optional[str] = None
    dispatched_at: Optional[datetime] = None
    is_template: bool = False
