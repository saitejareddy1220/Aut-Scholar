"""Integration tests for FastAPI endpoints (requires DB + Redis)"""

import pytest

pytestmark = pytest.mark.integration  # Mark all tests in this module as integration


@pytest.mark.asyncio
async def test_health_endpoint(async_client):
    """Test the health endpoint returns 200"""
    response = await async_client.get("/health")

    assert response.status_code == 200
    data = response.json()

    assert "status" in data
    assert "timestamp" in data
    assert "version" in data
    assert "services" in data


@pytest.mark.asyncio
async def test_root_endpoint(async_client):
    """Test the root endpoint"""
    response = await async_client.get("/")

    assert response.status_code == 200
    data = response.json()

    assert data["name"] == "Aut Scholar API"
    # Version comes from API, don't hard-assert specific value
    assert "version" in data
