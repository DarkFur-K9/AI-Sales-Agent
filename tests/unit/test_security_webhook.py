"""Unit tests for Webhook Security and Challenge Verification."""

import hashlib
import hmac
import pytest
from httpx import ASGITransport, AsyncClient
from app.core.security import verify_webhook_signature
from app.main import create_app


def test_verify_webhook_signature_valid():
    """Verify HMAC-SHA256 signature passes with matching secret."""
    secret = "test_meta_secret_123"
    payload = b'{"object":"whatsapp_business_account"}'
    mac = hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
    header = f"sha256={mac}"

    assert verify_webhook_signature(payload, header, secret) is True


def test_verify_webhook_signature_tampered_payload():
    """Verify signature fails when payload is tampered."""
    secret = "test_meta_secret_123"
    payload = b'{"object":"whatsapp_business_account"}'
    tampered = b'{"object":"tampered_account"}'
    mac = hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
    header = f"sha256={mac}"

    assert verify_webhook_signature(tampered, header, secret) is False


def test_verify_webhook_signature_missing_header():
    """Verify signature fails if header is absent when secret is configured."""
    secret = "test_meta_secret_123"
    payload = b'{"object":"whatsapp_business_account"}'

    assert verify_webhook_signature(payload, None, secret) is False
    assert verify_webhook_signature(payload, "invalid_format", secret) is False


@pytest.mark.asyncio
async def test_get_webhook_challenge_success():
    """Verify GET /webhook responds with hub.challenge when token matches."""
    from app.config import get_settings
    settings = get_settings()
    verify_token = settings.WHATSAPP_VERIFY_TOKEN or "test_token_123"

    app = create_app()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get(
            "/webhook",
            params={
                "hub.mode": "subscribe",
                "hub.verify_token": verify_token,
                "hub.challenge": "1158201244",
            },
        )
        assert response.status_code == 200
        assert response.text == "1158201244"


@pytest.mark.asyncio
async def test_get_webhook_challenge_invalid_mode():
    """Verify GET /webhook returns 400 when hub.mode is invalid."""
    app = create_app()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get(
            "/webhook",
            params={
                "hub.mode": "invalid_mode",
                "hub.verify_token": "any_token",
                "hub.challenge": "12345",
            },
        )
        assert response.status_code == 400
