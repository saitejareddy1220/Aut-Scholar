"""Mock provider for testing"""

import random
from typing import List

from packages.core.providers.base import (
    BaseProvider,
    ProviderError,
    ProviderErrorType,
)
from packages.core.providers.models import (
    ClassificationResult,
    EmbeddingResult,
    ResearchPlan,
)


class MockProvider(BaseProvider):
    """
    Mock provider for testing.

    Returns fake but realistic responses for all provider methods.
    Useful for unit tests without making real API calls.

    Features:
    - Configurable behavior (success, failure modes)
    - Deterministic responses (when using seed)
    - Fast execution (no network calls)
    """

    def __init__(
        self,
        should_fail: bool = False,
        failure_type: ProviderErrorType = ProviderErrorType.UNKNOWN,
        seed: int = 42,
    ):
        """
        Initialize mock provider.

        Args:
            should_fail: If True, all methods raise ProviderError
            failure_type: Type of error to raise when should_fail=True
            seed: Random seed for deterministic responses
        """
        self.should_fail = should_fail
        self.failure_type = failure_type
        self.seed = seed
        random.seed(seed)

    @property
    def name(self) -> str:
        return "mock"

    def _check_failure(self):
        """Raise error if configured to fail"""
        if self.should_fail:
            raise ProviderError(
                "Mock provider configured to fail",
                error_type=self.failure_type,
            )

    async def plan(self, goal: str, **kwargs) -> ResearchPlan:
        """Generate mock research plan"""
        self._check_failure()

        # Generate mock search queries based on goal
        words = goal.lower().split()
        key_terms = [w for w in words if len(w) > 4][:3]

        search_queries = [
            f"{term1} {term2}"
            for term1 in key_terms[:2]
            for term2 in key_terms[1:3]
            if term1 != term2
        ][:3]

        if not search_queries:
            search_queries = [goal]

        return ResearchPlan(
            goal=goal,
            search_queries=search_queries,
            date_range={"start": 2020, "end": 2024},
            max_papers=kwargs.get("max_papers", 10),
            sources=kwargs.get("sources", ["arxiv", "semantic_scholar"]),
            focus_areas=key_terms,
            exclusions=["tutorial", "survey"],
        )

    async def summarize(self, text: str, max_length: int = 200, **kwargs) -> str:
        """Generate mock summary"""
        self._check_failure()

        # Simple mock: take first N words
        words = text.split()
        summary_words = words[: min(max_length, len(words))]
        summary = " ".join(summary_words)

        if len(words) > max_length:
            summary += "..."

        return summary

    async def classify(
        self,
        text: str,
        labels: List[str],
        **kwargs,
    ) -> ClassificationResult:
        """Generate mock classification"""
        self._check_failure()

        if not labels:
            raise ProviderError(
                "No labels provided for classification",
                error_type=ProviderErrorType.INVALID_REQUEST,
            )

        # Generate mock scores (deterministic based on text length and labels)
        all_scores = {}
        for i, label in enumerate(labels):
            # Score based on label position and text features
            base_score = 1.0 / (i + 1)  # First label gets highest base score
            text_factor = (len(text) % 10) / 20  # Small variation from text
            score = min(base_score + text_factor, 1.0)
            all_scores[label] = round(score, 3)

        # Normalize scores
        total = sum(all_scores.values())
        all_scores = {k: round(v / total, 3) for k, v in all_scores.items()}

        # Get top label
        top_label = max(all_scores.items(), key=lambda x: x[1])

        return ClassificationResult(
            label=top_label[0],
            score=top_label[1],
            all_scores=all_scores,
        )

    async def embed(self, texts: List[str], **kwargs) -> List[EmbeddingResult]:
        """Generate mock embeddings"""
        self._check_failure()

        # Generate deterministic embeddings based on text
        dimension = kwargs.get("dimension", 768)

        results = []
        for text in texts:
            # Simple hash-based embedding (deterministic)
            random.seed(hash(text) % (2**32))
            embedding = [random.random() for _ in range(dimension)]

            results.append(
                EmbeddingResult(
                    text=text,
                    embedding=embedding,
                    model="mock-embed-v1",
                )
            )

        # Reset seed
        random.seed(self.seed)

        return results
