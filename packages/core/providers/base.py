"""Base provider interface and error types"""

from abc import ABC, abstractmethod
from enum import Enum
from typing import List

from packages.core.providers.models import (
    ClassificationResult,
    EmbeddingResult,
    ResearchPlan,
)


class ProviderErrorType(str, Enum):
    """Types of provider errors"""

    AUTHENTICATION = "authentication"
    RATE_LIMIT = "rate_limit"
    TIMEOUT = "timeout"
    INVALID_REQUEST = "invalid_request"
    INVALID_RESPONSE = "invalid_response"
    SERVICE_UNAVAILABLE = "service_unavailable"
    UNKNOWN = "unknown"


class ProviderError(Exception):
    """Base exception for provider errors"""

    def __init__(
        self,
        message: str,
        error_type: ProviderErrorType = ProviderErrorType.UNKNOWN,
        original_error: Exception = None,
    ):
        super().__init__(message)
        self.message = message
        self.error_type = error_type
        self.original_error = original_error

    def __repr__(self):
        return f"ProviderError(type={self.error_type}, message='{self.message}')"


class BaseProvider(ABC):
    """
    Abstract base class for model providers.

    This interface ensures all providers implement the same methods,
    allowing the rest of the codebase to be vendor-agnostic.
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Provider name for logging and error messages"""
        pass

    @abstractmethod
    async def plan(self, goal: str, **kwargs) -> ResearchPlan:
        """
        Generate a research plan from a goal.

        Args:
            goal: Research question or objective
            **kwargs: Additional provider-specific parameters

        Returns:
            ResearchPlan with search queries, filters, etc.

        Raises:
            ProviderError: On API error
        """
        pass

    @abstractmethod
    async def summarize(self, text: str, max_length: int = 200, **kwargs) -> str:
        """
        Summarize text.

        Args:
            text: Text to summarize
            max_length: Maximum summary length in words
            **kwargs: Additional provider-specific parameters

        Returns:
            Summary text

        Raises:
            ProviderError: On API error
        """
        pass

    @abstractmethod
    async def classify(
        self,
        text: str,
        labels: List[str],
        **kwargs,
    ) -> ClassificationResult:
        """
        Classify text into one of the given labels (zero-shot).

        Args:
            text: Text to classify
            labels: Candidate labels
            **kwargs: Additional provider-specific parameters

        Returns:
            ClassificationResult with predicted label and scores

        Raises:
            ProviderError: On API error
        """
        pass

    @abstractmethod
    async def embed(self, texts: List[str], **kwargs) -> List[EmbeddingResult]:
        """
        Generate embeddings for texts.

        Args:
            texts: List of texts to embed
            **kwargs: Additional provider-specific parameters

        Returns:
            List of EmbeddingResult objects

        Raises:
            ProviderError: On API error
        """
        pass

    async def close(self):
        """Clean up resources (optional, for providers with persistent connections)"""
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()
