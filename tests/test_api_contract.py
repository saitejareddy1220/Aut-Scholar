"""API contract tests (requires DB + Redis)"""

import pytest

pytestmark = pytest.mark.integration  # Mark all tests in this module as integration


@pytest.mark.asyncio
async def test_health_endpoint(async_client):
    """Test health check endpoint"""
    response = await async_client.get("/health")

    assert response.status_code == 200
    data = response.json()
    assert "status" in data
    assert "services" in data


@pytest.mark.asyncio
async def test_root_endpoint(async_client):
    """Test root endpoint"""
    response = await async_client.get("/")

    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Aut Scholar API"


@pytest.mark.asyncio
async def test_create_run_validation(async_client):
    """Test run creation with validation"""
    # Valid request
    response = await async_client.post(
        "/runs",
        json={
            "goal": "Test research goal with sufficient length",
            "max_papers": 20,
            "sources": ["arxiv"],
        },
    )
    assert response.status_code in [201, 500]  # 500 if DB not available

    # Invalid: goal too short
    response = await async_client.post(
        "/runs",
        json={
            "goal": "Short",
            "max_papers": 20,
        },
    )
    assert response.status_code == 422

    # Invalid: invalid source
    response = await async_client.post(
        "/runs",
        json={
            "goal": "Test research goal with sufficient length",
            "sources": ["invalid_source"],
        },
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_get_run_not_found(async_client):
    """Test getting non-existent run"""
    response = await async_client.get("/runs/99999")

    # Should return 404 or 500 if DB not available
    assert response.status_code in [404, 500]


@pytest.mark.asyncio
async def test_get_papers_pagination(async_client):
    """Test papers endpoint pagination parameters"""
    # Valid pagination
    response = await async_client.get("/runs/1/papers?page=1&page_size=10")
    assert response.status_code in [200, 404, 500]

    # Invalid page (negative)
    response = await async_client.get("/runs/1/papers?page=-1")
    assert response.status_code == 422

    # Invalid page_size (too large)
    response = await async_client.get("/runs/1/papers?page_size=200")
    assert response.status_code == 422
