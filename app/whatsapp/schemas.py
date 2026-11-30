"""Pydantic models for WhatsApp Cloud API Webhook payloads and messages."""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class WhatsAppProfile(BaseModel):
    name: Optional[str] = None


class WhatsAppContact(BaseModel):
    profile: Optional[WhatsAppProfile] = None
    wa_id: str


class WhatsAppMetadata(BaseModel):
    display_phone_number: Optional[str] = None
    phone_number_id: Optional[str] = None


class WhatsAppTextMessage(BaseModel):
    body: str


class WhatsAppMediaItem(BaseModel):
    id: str
    mime_type: Optional[str] = None
    sha256: Optional[str] = None
    filename: Optional[str] = None
    voice: Optional[bool] = None


class WhatsAppButtonReply(BaseModel):
    id: str
    title: str


class WhatsAppInteractive(BaseModel):
    type: str
    button_reply: Optional[WhatsAppButtonReply] = None


class WhatsAppIncomingMessage(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str = Field(alias="id")
    from_phone: str = Field(alias="from")
    timestamp: str
    type: str = "text"
    text: Optional[WhatsAppTextMessage] = None
    audio: Optional[WhatsAppMediaItem] = None
    voice: Optional[WhatsAppMediaItem] = None
    document: Optional[WhatsAppMediaItem] = None
    image: Optional[WhatsAppMediaItem] = None
    interactive: Optional[WhatsAppInteractive] = None


class WhatsAppValue(BaseModel):
    messaging_product: str = "whatsapp"
    metadata: Optional[WhatsAppMetadata] = None
    contacts: Optional[List[WhatsAppContact]] = None
    messages: Optional[List[WhatsAppIncomingMessage]] = None
    statuses: Optional[List[Dict[str, Any]]] = None


class WhatsAppChange(BaseModel):
    field: str
    value: WhatsAppValue


class WhatsAppEntry(BaseModel):
    id: str
    changes: List[WhatsAppChange]


class WhatsAppWebhookPayload(BaseModel):
    object: str
    entry: List[WhatsAppEntry] = Field(default_factory=list)
