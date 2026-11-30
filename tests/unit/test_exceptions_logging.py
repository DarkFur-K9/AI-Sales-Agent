"""Unit tests for custom exceptions and logging."""

import pytest
from httpx import ASGITransport, AsyncClient
from app.core.exceptions import AppError, NotFoundError, UnauthorizedError
from app.core.logging import sanitize_data
from app.main import create_app


def test_sanitize_data_masks_sensitive_keys():
    """Verify secrets are redacted in log formatting."""
    payload = {
        "user": "test_user",
        "api_key": "secret_key_123",
        "nested": {
            "whatsapp_access_token": "token_abc",
            "normal_field": "public_data",
        },
    }
    sanitized = sanitize_data(payload)
    assert sanitized["user"] == "test_user"
    assert sanitized["api_key"] == "***REDACTED***"
    assert sanitized["nested"]["whatsapp_access_token"] == "***REDACTED***"
    assert sanitized["nested"]["normal_field"] == "public_data"


@pytest.mark.asyncio
async def test_custom_app_error_handler():
    """Verify custom AppError instances return formatted JSON error response."""
    app = create_app()

    @app.get("/test-error")
    async def trigger_error():
        raise NotFoundError("Property listing not found", details={"property_id": "123"})

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/test-error")
        assert response.status_code == 404
        data = response.json()
        assert data["error"]["type"] == "NotFoundError"
        assert data["error"]["message"] == "Property listing not found"
        assert data["error"]["details"]["property_id"] == "123"
