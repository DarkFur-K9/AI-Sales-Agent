"""Unit tests for health endpoint."""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health_check_endpoint(client: AsyncClient):
    """Test that GET /health returns 200 OK and valid health metadata."""
    response = await client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["app_name"] == "Casagrand AI Sales Ecosystem"
    assert "version" in data
    assert "services" in data
    assert "timestamp" in data
