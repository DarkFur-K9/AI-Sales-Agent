"""Unit tests for WhatsApp Message Handler, Deduplication, and Debounce Batching."""

import asyncio
import pytest
from app.whatsapp.message_handler import WhatsAppMessageHandler
from app.whatsapp.schemas import WhatsAppIncomingMessage, WhatsAppTextMessage


@pytest.mark.asyncio
async def test_message_deduplication():
    """Verify that messages with identical wa_message_id are deduplicated."""
    handler = WhatsAppMessageHandler(pool=None, debounce_seconds=0.1)

    msg1 = WhatsAppIncomingMessage(
        id="wamid.12345",
        from_phone="919876543210",
        timestamp="1732800000",
        type="text",
        text=WhatsAppTextMessage(body="First message"),
    )

    msg1_duplicate = WhatsAppIncomingMessage(
        id="wamid.12345",
        from_phone="919876543210",
        timestamp="1732800001",
        type="text",
        text=WhatsAppTextMessage(body="First message duplicate"),
    )

    assert handler.is_duplicate("wamid.12345") is False
    assert handler.is_duplicate("wamid.12345") is True

    # Ingesting duplicate should return False
    accepted = await handler.ingest_message(msg1_duplicate)
    assert accepted is False


@pytest.mark.asyncio
async def test_debounce_batching_multiple_bubbles():
    """Verify multiple rapid messages from the same user are batched together."""
    sent_replies = []

    class MockWhatsAppClient:
        async def send_text_message(self, to_phone: str, text: str):
            sent_replies.append({"to": to_phone, "text": text})

    class MockOrchestrator:
        async def handle_turn(self, incoming_message: str, **kwargs):
            return {
                "reply": f"Received batched: {incoming_message}",
                "tokens_used": 10,
                "tool_calls_executed": [],
            }

    handler = WhatsAppMessageHandler(
        pool=None,
        orchestrator=MockOrchestrator(),
        client=MockWhatsAppClient(),
        debounce_seconds=0.15,
    )

    phone = "919999988888"

    # User sends 3 rapid messages
    msg_a = WhatsAppIncomingMessage(
        id="wamid.bubble_1",
        from_phone=phone,
        timestamp="1732800001",
        type="text",
        text=WhatsAppTextMessage(body="Hi"),
    )
    msg_b = WhatsAppIncomingMessage(
        id="wamid.bubble_2",
        from_phone=phone,
        timestamp="1732800002",
        type="text",
        text=WhatsAppTextMessage(body="Looking for 2BHK in OMR"),
    )
    msg_c = WhatsAppIncomingMessage(
        id="wamid.bubble_3",
        from_phone=phone,
        timestamp="1732800003",
        type="text",
        text=WhatsAppTextMessage(body="Under 65 Lakhs"),
    )

    await handler.ingest_message(msg_a)
    await asyncio.sleep(0.05)
    await handler.ingest_message(msg_b)
    await asyncio.sleep(0.05)
    await handler.ingest_message(msg_c)

    # Wait for debounce window (0.15s) to finish
    await asyncio.sleep(0.3)

    # Should produce exactly 1 combined AI turn instead of 3 fragmented turns
    assert len(sent_replies) == 1
    assert sent_replies[0]["to"] == phone
    assert "Hi\nLooking for 2BHK in OMR\nUnder 65 Lakhs" in sent_replies[0]["text"]
