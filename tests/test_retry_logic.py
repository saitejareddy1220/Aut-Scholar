"""Test BytezProvider retry logic"""

import pytest
from unittest.mock import AsyncMock, patch
import httpx

from packages.core.providers.bytez_provider import BytezProvider
from packages.core.providers.base import ProviderError


@pytest.mark.asyncio
async def test_bytez_retry_on_timeout():
    """Test that BytezProvider retries on timeout"""
    provider = BytezProvider(api_key="test_key")
    
    call_count = [0]
    
    async def mock_request(*args, **kwargs):
        call_count[0] += 1
        if call_count[0] < 3:
            # Fail first 2 attempts with timeout
            raise httpx.TimeoutException("Simulated timeout")
        # Succeed on 3rd attempt
        return {"error": None, "output": [0.1, 0.2, 0.3]}
    
    # Mock both the request and sleep to speed up test
    with patch.object(provider, '_make_request', side_effect=mock_request):
        with patch.object(provider, '_sleep_with_jitter', new_callable=AsyncMock):
            results = await provider.embed(["test"])
    
    # Should have retried and eventually succeeded
    assert len(results) == 1
    assert call_count[0] == 3
    
    await provider.close()


@pytest.mark.asyncio
async def test_bytez_retry_on_429():
    """Test that BytezProvider retries on rate limit (429)"""
    provider = BytezProvider(api_key="test_key")
    
    call_count = [0]
    
    async def mock_request(*args, **kwargs):
        call_count[0] += 1
        if call_count[0] < 2:
            # Fail first attempt with 429
            response = httpx.Response(429, text="Rate limited")
            raise httpx.HTTPStatusError("Rate limit", request=httpx.Request("POST", "http://test"), response=response)
        # Succeed on 2nd attempt
        return {"error": None, "output": [0.1, 0.2]}
    
    with patch.object(provider.client, 'request', new_callable=AsyncMock) as mock_client:
        # First call: 429 error
        error_response = httpx.Response(429, text="Rate limited", headers={})
        mock_client.side_effect = [
            httpx.HTTPStatusError("Rate limit", request=httpx.Request("POST", "http://test"), response=error_response),
            AsyncMock(status_code=200, json=lambda: {"error": None, "output": [0.1, 0.2]}, raise_for_status=lambda: None)
        ]
        
        with patch.object(provider, '_sleep_with_jitter', new_callable=AsyncMock):
            results = await provider.embed(["test"])
    
    # Should have retried once
    assert len(results) == 1
   assert mock_client.call_count == 2
    
    await provider.close()


@pytest.mark.asyncio
async def test_bytez_exhausts_retries():
    """Test that BytezProvider fails after exhausting retries"""
    provider = BytezProvider(api_key="test_key", max_retries=3)
    
    # Mock timeout on all attempts
    with patch.object(provider.client, 'request', side_effect=httpx.TimeoutException("Always timeout")):
        with patch.object(provider, '_sleep_with_jitter', new_callable=AsyncMock):
            with pytest.raises(ProviderError, match="timed out after 3 attempts"):
                await provider.embed(["test"])
    
    await provider.close()
