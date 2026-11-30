"""End-to-End Test Suite for Multimodal Inputs, Rate Limits & Resilience.

Covers:
1. Duplicate webhook deduplication
2. Debounce batching of rapid multiple messages
"""

import asyncio
import pytest
from app.whatsapp.message_handler import WhatsAppMessageHandler
from app.whatsapp.schemas import WhatsAppIncomingMessage, WhatsAppTextMessage


@pytest.mark.asyncio
async def test_duplicate_webhook_deduplication():
    """Verify identical wa_message_id is acknowledged but ignored on duplicate delivery."""
    handler = WhatsAppMessageHandler(pool=None, debounce_seconds=0.1)

    msg1 = WhatsAppIncomingMessage(
        id="wamid_e2e_dup_1",
        from_phone="919876543210",
        timestamp="1732800000",
        type="text",
        text=WhatsAppTextMessage(body="First message"),
    )

    msg1_dup = WhatsAppIncomingMessage(
        id="wamid_e2e_dup_1",
        from_phone="919876543210",
        timestamp="1732800001",
        type="text",
        text=WhatsAppTextMessage(body="Duplicate message"),
    )

    assert handler.is_duplicate("wamid_e2e_dup_1") is False
    assert handler.is_duplicate("wamid_e2e_dup_1") is True

    accepted = await handler.ingest_message(msg1_dup)
    assert accepted is False


@pytest.mark.asyncio
async def test_debounce_batching_multiple_messages():
    """Verify rapid consecutive message bubbles from same customer are batched into a single turn."""
    sent_replies = []

    class MockWhatsAppClient:
        async def send_text_message(self, to_phone: str, text: str):
            sent_replies.append({"to": to_phone, "text": text})

    class MockOrchestrator:
        async def handle_turn(self, incoming_message: str, **kwargs):
            return {
                "reply": f"Batched reply: {incoming_message}",
                "tokens_used": 10,
                "tool_calls_executed": [],
            }

    handler = WhatsAppMessageHandler(
        pool=None,
        orchestrator=MockOrchestrator(),
        client=MockWhatsAppClient(),
        debounce_seconds=0.15,
    )

    phone = "919999911111"

    msg_a = WhatsAppIncomingMessage(
        id="wamid.e2e_bubble_1",
        from_phone=phone,
        timestamp="1732800001",
        type="text",
        text=WhatsAppTextMessage(body="Hi"),
    )
    msg_b = WhatsAppIncomingMessage(
        id="wamid.e2e_bubble_2",
        from_phone=phone,
        timestamp="1732800002",
        type="text",
        text=WhatsAppTextMessage(body="I need 3BHK"),
    )
    msg_c = WhatsAppIncomingMessage(
        id="wamid.e2e_bubble_3",
        from_phone=phone,
        timestamp="1732800003",
        type="text",
        text=WhatsAppTextMessage(body="in Chennai"),
    )

    await handler.ingest_message(msg_a)
    await asyncio.sleep(0.04)
    await handler.ingest_message(msg_b)
    await asyncio.sleep(0.04)
    await handler.ingest_message(msg_c)

    await asyncio.sleep(0.3)

    assert len(sent_replies) == 1
    assert "Hi\nI need 3BHK\nin Chennai" in sent_replies[0]["text"]
