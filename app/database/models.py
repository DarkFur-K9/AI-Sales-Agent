"""Pydantic data models for Casagrand Database Entities."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field


class BaseDBModel(BaseModel):
    """Base Pydantic model for database entities."""
    model_config = ConfigDict(from_attributes=True)


# 1. Customer
class Customer(BaseDBModel):
    id: UUID
    phone_number: str
    name: Optional[str] = None
    preferred_language: str = "English"
    customer_segment: str = "Residential"
    first_contact_at: datetime
    last_contact_at: datetime
    is_active: bool = True
    created_at: datetime
    updated_at: datetime


# 2. Customer Profile
class CustomerProfile(BaseDBModel):
    id: UUID
    customer_id: UUID
    budget: Dict[str, Any] = Field(default_factory=dict)
    preferred_locations: List[str] = Field(default_factory=list)
    property_config: Dict[str, Any] = Field(default_factory=dict)
    property_purpose: Optional[str] = None
    lifestyle_requirements: List[str] = Field(default_factory=list)
    workplace_preferences: Dict[str, Any] = Field(default_factory=dict)
    buying_timeline: Optional[str] = None
    current_preferences: Dict[str, Any] = Field(default_factory=dict)
    previous_preferences: List[Dict[str, Any]] = Field(default_factory=list)
    objections: List[Dict[str, Any]] = Field(default_factory=list)
    lead_stage: str = "New"
    ai_summary: Optional[str] = None
    timezone: str = "Asia/Kolkata"
    updated_at: datetime


# 3. Conversation
class Conversation(BaseDBModel):
    id: UUID
    customer_id: UUID
    started_at: datetime
    last_message_at: datetime
    summary: Optional[str] = None
    is_active: bool = True


# 4. Message
class Message(BaseDBModel):
    id: UUID
    conversation_id: Optional[UUID] = None
    customer_id: UUID
    wa_message_id: str
    direction: str  # 'inbound' or 'outbound'
    message_type: str = "text"
    content: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
    processing_status: str = "received"
    received_at: datetime
    processed_at: Optional[datetime] = None
    tokens_used: int = 0


# 5. Property
class Property(BaseDBModel):
    id: UUID
    project_name: str
    city: str
    location: str
    category: str = "Residential"
    project_status: str = "ongoing"
    bhk_configs: List[str] = Field(default_factory=list)
    description: Optional[str] = None
    pricing: Dict[str, Any] = Field(default_factory=dict)
    location_info: Dict[str, Any] = Field(default_factory=dict)
    pricing_verified: bool = False
    source_url: Optional[str] = None
    last_verified_at: datetime
    created_at: datetime
    updated_at: datetime


# 6. Property Amenities
class PropertyAmenity(BaseDBModel):
    id: UUID
    property_id: UUID
    amenity_name: str
    amenity_category: str = "General"


# 7. Property Media
class PropertyMedia(BaseDBModel):
    id: UUID
    property_id: UUID
    media_type: str
    media_url: str
    caption: Optional[str] = None
    uploaded_at: datetime


# 8. Property Source
class PropertySource(BaseDBModel):
    id: UUID
    property_id: UUID
    source_type: str
    source_url: str
    last_scraped_at: datetime
    scrape_status: str = "success"
    raw_data_hash: Optional[str] = None


# 9. Shortlist
class Shortlist(BaseDBModel):
    id: UUID
    customer_id: UUID
    property_id: UUID
    reason: Optional[str] = None
    is_active: bool = True
    shortlisted_at: datetime
    rejection_reason: Optional[str] = None
    rejected_at: Optional[datetime] = None


# 10. Lead Stage
class LeadStage(BaseDBModel):
    id: UUID
    customer_id: UUID
    stage: str
    previous_stage: Optional[str] = None
    trigger_reason: Optional[str] = None
    qualification_scores: Dict[str, Any] = Field(default_factory=dict)
    changed_at: datetime


# 11. Follow-up
class FollowUp(BaseDBModel):
    id: UUID
    customer_id: UUID
    follow_up_type: str
    status: str = "pending"
    scheduled_at: datetime
    sent_at: Optional[datetime] = None
    message_content: Optional[str] = None
    template_name: Optional[str] = None
    attempt_count: int = 0
    next_retry_at: Optional[datetime] = None


# 12. Field Agent
class FieldAgent(BaseDBModel):
    id: UUID
    name: str
    phone_number: Optional[str] = None
    expertise_areas: List[str] = Field(default_factory=list)
    assigned_locations: List[str] = Field(default_factory=list)
    is_available: bool = True
    current_workload: int = 0
    is_simulated: bool = True


# 13. Appointment
class Appointment(BaseDBModel):
    id: UUID
    customer_id: UUID
    property_id: UUID
    field_agent_id: Optional[UUID] = None
    scheduled_at: datetime
    status: str = "scheduled"
    customer_notes: Optional[str] = None
    feedback: Optional[str] = None
    feedback_rating: Optional[int] = None
    confirmed_at: Optional[datetime] = None
    reminder_sent_at: Optional[datetime] = None
    cancelled_at: Optional[datetime] = None
    cancellation_reason: Optional[str] = None


# 14. Handover Request
class HandoverRequest(BaseDBModel):
    id: UUID
    customer_id: UUID
    handover_type: str
    status: str = "pending"
    reason: Optional[str] = None
    context_summary: Optional[str] = None
    customer_snapshot: Dict[str, Any] = Field(default_factory=dict)
    assigned_executive: Optional[str] = None
    is_simulated: bool = True
    created_at: datetime
    resolved_at: Optional[datetime] = None


# 15. Consent Record
class ConsentRecord(BaseDBModel):
    id: UUID
    customer_id: UUID
    consent_type: str
    is_granted: bool = True
    granted_at: datetime
    revoked_at: Optional[datetime] = None
    revocation_reason: Optional[str] = None


# 16. Uploaded File
class UploadedFile(BaseDBModel):
    id: UUID
    customer_id: UUID
    message_id: Optional[UUID] = None
    file_type: str
    wa_media_id: Optional[str] = None
    storage_path: Optional[str] = None
    extracted_text: Optional[str] = None
    processing_status: str = "pending"
    uploaded_at: datetime
