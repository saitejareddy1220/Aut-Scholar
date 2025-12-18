"""Unit tests for provider abstraction using MockProvider (no Docker required)"""

import pytest

from packages.core.providers import (
    BytezProvider,
    ClassificationResult,
    EmbeddingResult,
    MockProvider,
    ProviderError,
    ProviderErrorType,
    ResearchPlan,
)

pytestmark = pytest.mark.unit  # Mark all tests as unit tests


class TestMockProvider:
    """Test MockProvider functionality"""

    @pytest.mark.asyncio
    async def test_plan_success(self):
        """Test successful plan generation"""
        provider = MockProvider()

        plan = await provider.plan("quantum computing for cryptography")

        assert isinstance(plan, ResearchPlan)
        assert plan.goal == "quantum computing for cryptography"
        assert len(plan.search_queries) > 0
        assert plan.max_papers == 10  # default
        assert "arxiv" in plan.sources
        assert "semantic_scholar" in plan.sources

    @pytest.mark.asyncio
    async def test_plan_with_custom_params(self):
        """Test plan with custom parameters"""
        provider = MockProvider()

        plan = await provider.plan(
            "machine learning",
            max_papers=20,
            sources=["arxiv"],
        )

        assert plan.max_papers == 20
        assert plan.sources == ["arxiv"]

    @pytest.mark.asyncio
    async def test_summarize_success(self):
        """Test successful text summarization"""
        provider = MockProvider()

        text = "This is a long text. " * 50  # 100 words
        summary = await provider.summarize(text, max_length=10)

        assert isinstance(summary, str)
        assert len(summary) < len(text)
        assert len(summary.split()) <= 11  # max_length + ellipsis

    @pytest.mark.asyncio
    async def test_summarize_short_text(self):
        """Test summarizing text shorter than max_length"""
        provider = MockProvider()

        text = "Short text here"
        summary = await provider.summarize(text, max_length=100)

        assert summary == text  # No summarization needed
        assert "..." not in summary

    @pytest.mark.asyncio
    async def test_classify_success(self):
        """Test successful classification"""
        provider = MockProvider()

        result = await provider.classify(
            text="This paper discusses deep learning for computer vision",
            labels=["machine_learning", "nlp", "computer_vision"],
        )

        assert isinstance(result, ClassificationResult)
        assert result.label in ["machine_learning", "nlp", "computer_vision"]
        assert 0.0 <= result.score <= 1.0
        assert len(result.all_scores) == 3
        assert sum(result.all_scores.values()) == pytest.approx(1.0, abs=0.01)

    @pytest.mark.asyncio
    async def test_classify_single_label(self):
        """Test classification with single label"""
        provider = MockProvider()

        result = await provider.classify(
            text="Test text",
            labels=["category_a"],
        )

        assert result.label == "category_a"
        assert result.score > 0.0

    @pytest.mark.asyncio
    async def test_classify_no_labels_raises_error(self):
        """Test classification without labels raises error"""
        provider = MockProvider()

        with pytest.raises(ProviderError) as exc_info:
            await provider.classify(text="Test", labels=[])

        assert exc_info.value.error_type == ProviderErrorType.INVALID_REQUEST

    @pytest.mark.asyncio
    async def test_embed_success(self):
        """Test successful embedding generation"""
        provider = MockProvider()

        texts = ["text one", "text two", "text three"]
        results = await provider.embed(texts)

        assert len(results) == 3
        for i, result in enumerate(results):
            assert isinstance(result, EmbeddingResult)
            assert result.text == texts[i]
            assert len(result.embedding) == 768  # default dimension
            assert result.model == "mock-embed-v1"

    @pytest.mark.asyncio
    async def test_embed_custom_dimension(self):
        """Test embedding with custom dimension"""
        provider = MockProvider()

        results = await provider.embed(["test"], dimension=128)

        assert len(results[0].embedding) == 128

    @pytest.mark.asyncio
    async def test_embed_deterministic(self):
        """Test embeddings are deterministic for same text"""
        provider1 = MockProvider(seed=42)
        provider2 = MockProvider(seed=42)

        results1 = await provider1.embed(["same text"])
        results2 = await provider2.embed(["same text"])

        assert results1[0].embedding == results2[0].embedding

    @pytest.mark.asyncio
    async def test_provider_configured_to_fail(self):
        """Test provider fails when configured"""
        provider = MockProvider(
            should_fail=True,
            failure_type=ProviderErrorType.SERVICE_UNAVAILABLE,
        )

        with pytest.raises(ProviderError) as exc_info:
            await provider.plan("test goal")

        assert exc_info.value.error_type == ProviderErrorType.SERVICE_UNAVAILABLE

        with pytest.raises(ProviderError):
            await provider.summarize("test text")

        with pytest.raises(ProviderError):
            await provider.classify("text", ["label"])

        with pytest.raises(ProviderError):
            await provider.embed(["text"])

    @pytest.mark.asyncio
    async def test_context_manager(self):
        """Test provider as context manager"""
        async with MockProvider() as provider:
            plan = await provider.plan("test goal")
            assert isinstance(plan, ResearchPlan)


class TestBytezProvider:
    """Test BytezProvider (with stubs)"""

    def test_initialization_without_api_key_raises_error(self):
        """Test BytezProvider requires API key"""
        import os

        # Save and remove env var
        original_key = os.environ.get("BYTEZ_API_KEY")
        if "BYTEZ_API_KEY" in os.environ:
            del os.environ["BYTEZ_API_KEY"]

        try:
            with pytest.raises(ProviderError) as exc_info:
                BytezProvider()

            assert exc_info.value.error_type == ProviderErrorType.AUTHENTICATION
        finally:
            # Restore env var
            if original_key:
                os.environ["BYTEZ_API_KEY"] = original_key

    def test_initialization_with_api_key(self):
        """Test BytezProvider initializes with API key"""
        provider = BytezProvider(api_key="test_key_123")

        assert provider.name == "bytez"
        assert provider.api_key == "test_key_123"

    @pytest.mark.asyncio
    async def test_plan_not_implemented(self):
        """Test plan() raises NotImplementedError (stub)"""
        provider = BytezProvider(api_key="test_key")

        with pytest.raises(NotImplementedError) as exc_info:
            await provider.plan("test goal")

        assert "TODO" in str(exc_info.value)

        await provider.close()

    @pytest.mark.asyncio
    async def test_summarize_not_implemented(self):
        """Test summarize() raises NotImplementedError (stub)"""
        provider = BytezProvider(api_key="test_key")

        with pytest.raises(NotImplementedError):
            await provider.summarize("test text")

        await provider.close()


class TestProviderInterface:
    """Test provider interface compliance"""

    @pytest.mark.asyncio
    async def test_mock_provider_implements_interface(self):
        """Test MockProvider implements all interface methods"""
        provider = MockProvider()

        # Verify all methods exist and work
        plan = await provider.plan("goal")
        assert isinstance(plan, ResearchPlan)

        summary = await provider.summarize("text")
        assert isinstance(summary, str)

        classification = await provider.classify("text", ["label"])
        assert isinstance(classification, ClassificationResult)

        embeddings = await provider.embed(["text"])
        assert isinstance(embeddings, list)
        assert all(isinstance(e, EmbeddingResult) for e in embeddings)

    @pytest.mark.asyncio
    async def test_bytez_provider_implements_interface(self):
        """Test BytezProvider has all interface methods (even if stubbed)"""
        provider = BytezProvider(api_key="test_key")

        # Verify methods exist (will raise NotImplementedError due to stubs)
        assert hasattr(provider, "plan")
        assert hasattr(provider, "summarize")
        assert hasattr(provider, "classify")
        assert hasattr(provider, "embed")
        assert provider.name == "bytez"

        await provider.close()


class TestProviderErrors:
    """Test provider error handling"""

    def test_provider_error_creation(self):
        """Test ProviderError creation"""
        error = ProviderError(
            "Test error",
            error_type=ProviderErrorType.TIMEOUT,
        )

        assert str(error) == "Test error"
        assert error.error_type == ProviderErrorType.TIMEOUT
        assert error.message == "Test error"

    def test_provider_error_with_original(self):
        """Test ProviderError with original exception"""
        original = ValueError("Original error")

        error = ProviderError(
            "Wrapped error",
            error_type=ProviderErrorType.INVALID_REQUEST,
            original_error=original,
        )

        assert error.original_error == original

    def test_error_types_enum(self):
        """Test ProviderErrorType enum values"""
        assert ProviderErrorType.AUTHENTICATION == "authentication"
        assert ProviderErrorType.RATE_LIMIT == "rate_limit"
        assert ProviderErrorType.TIMEOUT == "timeout"
        assert ProviderErrorType.INVALID_REQUEST == "invalid_request"
        assert ProviderErrorType.INVALID_RESPONSE == "invalid_response"
        assert ProviderErrorType.SERVICE_UNAVAILABLE == "service_unavailable"
        assert ProviderErrorType.UNKNOWN == "unknown"
