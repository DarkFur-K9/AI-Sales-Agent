"""Shared pytest fixtures."""

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from app.config import Settings
from app.main import create_app


@pytest.fixture
def test_settings() -> Settings:
    """Provide isolated test settings."""
    return Settings(
        ENVIRONMENT="test",
        DEBUG=True,
        ADMIN_API_KEY="test_admin_key",
        SECRET_KEY="test_secret",
    )


@pytest_asyncio.fixture
async def client() -> AsyncClient:
    """Provide an async HTTP test client."""
    app = create_app()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
