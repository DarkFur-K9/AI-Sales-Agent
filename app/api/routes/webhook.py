"""FastAPI webhook routes for Meta WhatsApp Business Cloud API."""

import json
import logging
from typing import Any, Dict, Optional
from fastapi import APIRouter, BackgroundTasks, Header, HTTPException, Query, Request, Response
from fastapi.responses import PlainTextResponse

from app.config import get_settings
from app.core.security import verify_webhook_signature
from app.whatsapp.message_handler import WhatsAppMessageHandler
from app.whatsapp.schemas import WhatsAppWebhookPayload

logger = logging.getLogger("casagrand.api.webhook")

router = APIRouter(prefix="/webhook", tags=["WhatsApp Webhook"])

# Global message handler instance
_message_handler: Optional[WhatsAppMessageHandler] = None


def get_message_handler() -> WhatsAppMessageHandler:
    """Return singleton WhatsAppMessageHandler instance."""
    global _message_handler
    if _message_handler is None:
        _message_handler = WhatsAppMessageHandler()
    return _message_handler


@router.get("", response_class=PlainTextResponse)
async def verify_webhook(
    hub_mode: Optional[str] = Query(None, alias="hub.mode"),
    hub_verify_token: Optional[str] = Query(None, alias="hub.verify_token"),
    hub_challenge: Optional[str] = Query(None, alias="hub.challenge"),
):
    """Meta Webhook Challenge Verification Endpoint.
    
    Meta sends GET request when configuring webhook callback URL in the Developer Portal.
    """
    settings = get_settings()
    expected_token = settings.WHATSAPP_VERIFY_TOKEN

    logger.info(f"Webhook verification challenge received: mode={hub_mode}, token={hub_verify_token}")

    if hub_mode == "subscribe":
        if expected_token and hub_verify_token == expected_token:
            logger.info("Webhook verification challenge succeeded.")
            return hub_challenge or ""
        elif not expected_token:
            # Dev convenience: if verify token is not set, allow challenge with warning
            logger.warning("WHATSAPP_VERIFY_TOKEN not set in environment; allowing challenge in development mode.")
            return hub_challenge or ""
        else:
            logger.error("Webhook verification token mismatch.")
            raise HTTPException(status_code=403, detail="Verification token mismatch")

    raise HTTPException(status_code=400, detail="Invalid hub.mode parameter")


@router.post("")
async def receive_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    x_hub_signature_256: Optional[str] = Header(None, alias="X-Hub-Signature-256"),
):
    """Meta Webhook Inbound Message Ingestion.
    
    Verifies HMAC-SHA256 signature, extracts messages, and returns 200 OK in <500ms
    while dispatching processing to the background debounce handler.
    """
    settings = get_settings()
    raw_body = await request.body()

    # 1. Validate Meta signature
    if not verify_webhook_signature(raw_body, x_hub_signature_256, settings.META_APP_SECRET):
        logger.error("Rejected webhook POST: HMAC-SHA256 signature validation failed.")
        raise HTTPException(status_code=403, detail="Invalid signature")

    # 2. Parse payload
    try:
        data = json.loads(raw_body.decode("utf-8"))
    except Exception as e:
        logger.error(f"Malformed JSON in webhook POST: {e}")
        return Response(content="INVALID_JSON", status_code=200)

    # Fast acknowledge: Meta expects 200 OK within 500ms
    handler = get_message_handler()

    # Extract entries and messages
    entries = data.get("entry", [])
    for entry in entries:
        for change in entry.get("changes", []):
            val = change.get("value", {})
            contacts = val.get("contacts", [])
            sender_name = contacts[0].get("profile", {}).get("name") if contacts else None

            for msg_dict in val.get("messages", []):
                try:
                    from app.whatsapp.schemas import WhatsAppIncomingMessage
                    msg = WhatsAppIncomingMessage.model_validate(msg_dict)
                    # Schedule asynchronous debounced processing
                    background_tasks.add_task(handler.ingest_message, msg, sender_name)
                except Exception as e:
                    logger.error(f"Failed to parse incoming WhatsApp message item: {e}")

    return {"status": "EVENT_RECEIVED"}
