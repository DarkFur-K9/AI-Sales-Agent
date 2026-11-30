"""Pydantic schemas for Site Visit Appointments and Management."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID
from pydantic import BaseModel, Field


class BookAppointmentRequest(BaseModel):
    """Customer request to book a site visit appointment."""
    customer_id: UUID
    property_name: str
    scheduled_at: datetime
    customer_notes: Optional[str] = None


class RescheduleAppointmentRequest(BaseModel):
    """Request to reschedule an existing appointment to a new slot."""
    appointment_id: UUID
    new_scheduled_at: datetime
    reason: Optional[str] = "Customer requested alternative time"


class CancelAppointmentRequest(BaseModel):
    """Request to cancel an appointment."""
    appointment_id: UUID
    cancellation_reason: str = "Customer requested cancellation"


class PostVisitFeedbackRequest(BaseModel):
    """Customer feedback and rating collected after completing a site visit."""
    appointment_id: UUID
    feedback: str
    feedback_rating: int = Field(ge=1, le=5)


class AppointmentResult(BaseModel):
    """Structured response for appointment operations."""
    status: str  # confirmed, conflict, rescheduled, cancelled, completed
    appointment_id: Optional[UUID] = None
    property_id: Optional[UUID] = None
    project_name: str
    scheduled_at: Optional[datetime] = None
    assigned_agent_name: Optional[str] = None
    assigned_agent_phone: Optional[str] = None
    customer_notes: Optional[str] = None
    is_simulated: bool = True
    message: str
    alternative_slots: List[str] = Field(default_factory=list)
