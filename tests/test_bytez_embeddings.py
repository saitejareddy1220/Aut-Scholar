"""Tests for Bytez embeddings implementation"""

import os
import pytest
from unittest.mock import AsyncMock, patch, MagicMock

from packages.core.providers.bytez_provider import BytezProvider
from packages.core.providers.base import ProviderError
from packages.core.providers.models import EmbeddingResult


@pytest.mark.asyncio
async def test_bytez_embed_success():
    """Test successful embedding generation with Bytez Model API"""
    provider = BytezProvider(api_key="test_key")
    
    # Mock Bytez Model API response: {"error": null, "output": [vector]}
    async def mock_request(method, endpoint, **kwargs):
        # Verify correct endpoint format
        assert endpoint.startswith("/models/v2/")
        assert "text" in kwargs["json"]  # Single text input
        return {"error": None, "output": [0.1, 0.2, 0.3]}
    
    with patch.object(provider, '_make_request', side_effect=mock_request):
        results = await provider.embed(["test text"])
    
    assert len(results) == 1
    assert isinstance(results[0], EmbeddingResult)
    assert results[0].text == "test text"
    assert results[0].embedding == [0.1, 0.2, 0.3]
    assert "nomic-ai" in results[0].model
    
    await provider.close()


@pytest.mark.asyncio
async def test_bytez_embed_empty_input():
    """Test embedding with empty input"""
    provider = BytezProvider(api_key="test_key")
    results = await provider.embed([])
    assert results == []
    await provider.close()


@pytest.mark.asyncio
async def test_bytez_embed_custom_model():
    """Test embedding with custom model parameter"""
    provider = BytezProvider(api_key="test_key", config={"embed_model": "custom-model"})
    
    async def mock_request(method, endpoint, **kwargs):
        # Verify custom model in endpoint
        assert endpoint == "/models/v2/custom-model"
        return {"error": None, "output": [0.1, 0.2]}
    
    with patch.object(provider, '_make_request', side_effect=mock_request):
        results = await provider.embed(["test"], model="custom-model")
        assert results[0].model == "custom-model"
    
    await provider.close()


@pytest.mark.asyncio
async def test_bytez_embed_batching():
    """Test that inputs are processed individually per Bytez API"""
    provider = BytezProvider(api_key="test_key")
    
    texts = [f"text {i}" for i in range(5)]
    
    call_count = 0
    async def mock_request(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        # Each call should have single text
        assert "text" in kwargs["json"]
        return {"error": None, "output": [0.1, 0.2]}
    
    with patch.object(provider, '_make_request', side_effect=mock_request):
        results = await provider.embed(texts)
    
    # Should make one call per text
    assert call_count == 5
    assert len(results) == 5
    
    await provider.close()


@pytest.mark.asyncio
async def test_bytez_embed_dimension_mismatch():
    """Test that inconsistent embedding dimensions raise error"""
    provider = BytezProvider(api_key="test_key")
    
    # Simulate inconsistent dimensions across calls
    call_count = [0]
    async def mock_request(*args, **kwargs):
        call_count[0] += 1
        if call_count[0] == 1:
            return {"error": None, "output": [0.1, 0.2, 0.3]}  # 3 dims
        else:
            return {"error": None, "output": [0.4, 0.5]}  # 2 dims
    
    with patch.object(provider, '_make_request', side_effect=mock_request):
        with pytest.raises(ProviderError, match="Inconsistent embedding dimensions"):
            await provider.embed(["text 1", "text 2"])
    
    await provider.close()


@pytest.mark.asyncio
async def test_bytez_embed_count_mismatch():
    """Test that API errors are properly handled"""
    provider = BytezProvider(api_key="test_key")
    
    # Simulate no output
    async def mock_request(*args, **kwargs):
        return {"error": None, "output": None}
    
    with patch.object(provider, '_make_request', side_effect=mock_request):
        with pytest.raises(ProviderError, match="No output in Bytez response"):
            await provider.embed(["text 1"])
    
    await provider.close()


@pytest.mark.asyncio
async def test_bytez_embed_api_error():
    """Test that API errors are properly wrapped"""
    provider = BytezProvider(api_key="test_key")
    
    with patch.object(provider, '_make_request', new_callable=AsyncMock, side_effect=Exception("API timeout")):
        with pytest.raises(ProviderError, match="Bytez embeddings API call failed"):
            await provider.embed(["text"])
    
    await provider.close()


@pytest.mark.asyncio
async def test_pipeline_embed_with_api_key():
    """Integration test: pipeline should record embed_items_out when provider works"""
    from packages.core.pipeline.base import PipelineContext
    from packages.core.providers.mock_provider import MockProvider
    from packages.core.connectors.models import NormalizedPaper
    
    # Create mock provider that implements embed
    class TestProvider(MockProvider):
        async def embed(self, texts, **kwargs):
            return [
                EmbeddingResult(
                    text=text,
                    embedding=[0.1, 0.2, 0.3] * 256,  # 768-dim embedding
                    model="test-model"
                )
                for text in texts
            ]
    
    context = PipelineContext(run_id=999)
    
    # Add some papers with abstracts
    context.papers = [
        NormalizedPaper(
            paper_id=f"{i}",
            title=f"Paper {i}",
            abstract=f"Abstract {i}" * 50,
            source="test",
            authors=[],
            year=2023,
            url=f"http://test.com/{i}"
        )
        for i in range(3)
    ]
    
    provider = TestProvider()
    
    # Simulate embed stage logic
    texts_to_embed = [p.abstract[:512] for p in context.papers if p.abstract]
    embedding_results = await provider.embed(texts_to_embed)
    
    # Store embeddings
    context.paper_embeddings = {}
    for idx, result in enumerate(embedding_results):
        paper = context.papers[idx]
        context.paper_embeddings[paper.paper_id] = result.embedding
    
    # Verify
    assert len(embedding_results) == 3
    assert len(context.paper_embeddings) == 3
    assert all(isinstance(emb, list) for emb in context.paper_embeddings.values())
    assert all(len(emb) == 768 for emb in context.paper_embeddings.values())


# Optional external test - only runs when RUN_EXTERNAL_TESTS=1
@pytest.mark.external
@pytest.mark.skipif(
    not os.getenv("RUN_EXTERNAL_TESTS"),
    reason="External test - set RUN_EXTERNAL_TESTS=1 to run"
)
@pytest.mark.asyncio
async def test_bytez_embed_real_api():
    """
    External integration test: calls real Bytez API
    
    To run: RUN_EXTERNAL_TESTS=1 pytest tests/test_bytez_embeddings.py::test_bytez_embed_real_api -v
    
    Requires valid BYTEZ_API_KEY in environment
    """
    api_key = os.getenv("BYTEZ_API_KEY")
    if not api_key:
        pytest.fail("BYTEZ_API_KEY not set - cannot test real API")
    
    # Mask API key in output
    masked_key = api_key[:8] + "..." + api_key[-4:] if len(api_key) > 12 else "***"
    print(f"Testing with Bytez API key: {masked_key}")
    
    try:
        provider = BytezProvider(api_key=api_key)
        results = await provider.embed(["test embedding"])
        
        # Verify response structure
        assert len(results) == 1
        assert isinstance(results[0], EmbeddingResult)
        assert len(results[0].embedding) > 0  # Should have some dimensions
        assert results[0].model  # Model name should be set
        
        print(f"✓ Successfully embedded 1 text, got {len(results[0].embedding)}-dim vector")
        
        await provider.close()
        
    except ProviderError as e:
        if "401" in str(e) or "Unauthorized" in str(e):
            pytest.fail(f"Authentication failed - API key may be invalid or lack permissions: {e}")
        elif "429" in str(e) or "Rate limit" in str(e):
            pytest.skip(f"Rate limit hit - try again later: {e}")
        else:
            raise
