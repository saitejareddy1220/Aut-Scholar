"""Test OpenAPI schema generation"""

import pytest
from httpx import AsyncClient, ASGITransport

from apps.api.main import app


@pytest.mark.asyncio
async def test_openapi_json_returns_200():
    """Test that /openapi.json endpoint returns 200 and valid schema"""
    async with app.router.lifespan_context(app):
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.get("/openapi.json")

            assert response.status_code == 200
            data = response.json()

            # Verify it's a valid OpenAPI schema
            assert "openapi" in data
            assert "info" in data
            assert "paths" in data


@pytest.mark.asyncio
async def test_swagger_docs_renders():
    """Test that /docs endpoint returns 200"""
    async with app.router.lifespan_context(app):
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.get("/docs")

            assert response.status_code == 200
            assert "text/html" in response.headers["content-type"]
