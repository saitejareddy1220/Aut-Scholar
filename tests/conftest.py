"""Pytest configuration and shared fixtures"""

import pytest
from httpx import AsyncClient, ASGITransport

from apps.api.main import app


@pytest.fixture
def event_loop():
    """Create an instance of the default event loop for the test session."""
    import asyncio
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
async def async_client():
    """Create an async HTTP client for testing FastAPI app"""
    # Manually trigger app lifespan to initialize DB and Redis
    async with app.router.lifespan_context(app):
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test"
        ) as client:
            yield client


@pytest.fixture
def mock_api_key():
    """Provide a mock API key for testing"""
    return "mock_api_key_12345"


@pytest.fixture
def sample_query():
    """Sample research query for testing"""
    return "quantum computing applications in cryptography"
