"""Integration tests for WhatsApp Webhook POST and fast ingestion."""

import json
import pytest
from httpx import ASGITransport, AsyncClient
from app.main import create_app


@pytest.mark.asyncio
async def test_webhook_post_fast_acknowledgment():
    """Verify POST /webhook returns 200 OK immediately with EVENT_RECEIVED."""
    app = create_app()
    transport = ASGITransport(app=app)

    payload = {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "id": "100200300400500",
                "changes": [
                    {
                        "field": "messages",
                        "value": {
                            "messaging_product": "whatsapp",
                            "metadata": {
                                "display_phone_number": "+919876543210",
                                "phone_number_id": "100200300400",
                            },
                            "contacts": [
                                {
                                    "profile": {"name": "Vijay"},
                                    "wa_id": "919876543210",
                                }
                            ],
                            "messages": [
                                {
                                    "from": "919876543210",
                                    "id": "wamid.HBgLTestPipeline123",
                                    "timestamp": "1732800000",
                                    "type": "text",
                                    "text": {"body": "Vanakkam, what are your 3BHK projects in Chennai?"},
                                }
                            ],
                        },
                    }
                ],
            }
        ],
    }

    raw_bytes = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    from app.config import get_settings
    import hashlib
    import hmac
    settings = get_settings()
    if settings.META_APP_SECRET:
        mac = hmac.new(settings.META_APP_SECRET.encode(), raw_bytes, hashlib.sha256).hexdigest()
        headers["X-Hub-Signature-256"] = f"sha256={mac}"

    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.post(
            "/webhook",
            content=raw_bytes,
            headers=headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data.get("status") == "EVENT_RECEIVED"
