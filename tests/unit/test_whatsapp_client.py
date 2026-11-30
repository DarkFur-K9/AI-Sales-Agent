"""Unit tests for WhatsApp Outbound Client and formatting."""

import pytest
from app.whatsapp.client import WhatsAppClient


def test_clean_phone_number():
    """Verify phone normalization handles various input formats."""
    assert WhatsAppClient.clean_phone_number("+91-98765-43210") == "919876543210"
    assert WhatsAppClient.clean_phone_number("+91 98765 43210") == "919876543210"
    assert WhatsAppClient.clean_phone_number("919876543210") == "919876543210"
    assert WhatsAppClient.clean_phone_number("+(91) 987-654-3210") == "919876543210"


@pytest.mark.asyncio
async def test_simulated_outbound_when_unconfigured():
    """Verify client operates in simulated fallback mode without real API credentials."""
    client = WhatsAppClient(phone_number_id="", access_token="")
    assert client.is_configured is False

    res = await client.send_text_message(to_phone="+919876543210", text="Hello from Casagrand AI")
    assert res.get("is_simulated") is True
    assert "messages" in res
    assert res["messages"][0]["id"].startswith("wamid.simulated_")


@pytest.mark.asyncio
async def test_interactive_buttons_simulated():
    """Verify interactive button message payload generation in fallback mode."""
    client = WhatsAppClient(phone_number_id="", access_token="")

    buttons = [
        {"id": "btn_site_visit", "title": "Book Site Visit"},
        {"id": "btn_pricing", "title": "View Pricing Sheet"},
    ]
    res = await client.send_interactive_buttons(
        to_phone="919876543210",
        body_text="Would you like to schedule a site visit?",
        buttons=buttons,
    )
    assert res.get("is_simulated") is True
