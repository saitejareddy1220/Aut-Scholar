"""Ranking stage: compute final scores"""

import logging
from datetime import datetime
from typing import Dict, List

import numpy as np

from packages.core.connectors import NormalizedPaper
from packages.core.pipeline.base import PipelineContext, PipelineError, PipelineStage

logger = logging.getLogger(__name__)


class RankedPaper:
    """Paper with computed scores"""

    def __init__(
        self,
        paper: NormalizedPaper,
        relevance_score: float = 0.0,
        recency_score: float = 0.0,
        citation_score: float = 0.0,
        final_score: float = 0.0,
    ):
        self.paper = paper
        self.relevance_score = relevance_score
        self.recency_score = recency_score
        self.citation_score = citation_score
        self.final_score = final_score


async def rank_papers(
    context: PipelineContext,
    papers: List[NormalizedPaper],
    query_embedding: List[float] = None,
    paper_embeddings: Dict[str, List[float]] = None,
    relevance_weight: float = 0.5,
    recency_weight: float = 0.3,
    citation_weight: float = 0.2,
) -> List[RankedPaper]:
    """
    Rank papers using relevance, recency, and citations.

    Args:
        context: Pipeline context
        papers: List of papers to rank
        query_embedding: Embedding of research goal (for relevance)
        paper_embeddings: Dict of paper_id -> embedding
        relevance_weight: Weight for semantic relevance (default: 0.5)
        recency_weight: Weight for recency (default: 0.3)
        citation_weight: Weight for citations (default: 0.2)

    Returns:
        List of RankedPaper objects sorted by final_score (descending)

    Raises:
        PipelineError: On ranking failure
    """

    context.set_stage(PipelineStage.RANK_CLUSTER)
    stage_start = datetime.utcnow()

    try:
        ranked_papers = []

        # Compute individual scores
        for paper in papers:
            # 1. Relevance score (cosine similarity if embeddings available)
            relevance_score = _compute_relevance_score(paper, query_embedding, paper_embeddings)

            # 2. Recency score
            recency_score = _compute_recency_score(paper)

            # 3. Citation score
            citation_score = _compute_citation_score(paper, papers)

            # 4. Final weighted score
            final_score = (
                relevance_weight * relevance_score
                + recency_weight * recency_score
                + citation_weight * citation_score
            )

            ranked_papers.append(
                RankedPaper(
                    paper=paper,
                    relevance_score=relevance_score,
                    recency_score=recency_score,
                    citation_score=citation_score,
                    final_score=final_score,
                )
            )

        # Sort by final score (descending)
        ranked_papers.sort(key=lambda rp: rp.final_score, reverse=True)

        # Record metrics
        duration = (datetime.utcnow() - stage_start).total_seconds()
        context.add_metric("rank", "papers_ranked", len(ranked_papers), "papers")
        context.add_metric(
            "rank", "avg_final_score", np.mean([rp.final_score for rp in ranked_papers]), "score"
        )
        context.add_metric("rank", "duration", duration, "seconds")

        if ranked_papers:
            context.add_metric("rank", "top_score", ranked_papers[0].final_score, "score")

        logger.info(
            f"[Run {context.run_id}] Ranked {len(ranked_papers)} papers "
            f"(top score: {(ranked_papers[0].final_score if ranked_papers else 0):.3f})"
        )

        context.ranked_papers = ranked_papers
        return ranked_papers

    except Exception as e:
        logger.error(f"[Run {context.run_id}] Ranking failed: {e}")
        raise PipelineError(f"Ranking failed: {e}", stage=PipelineStage.RANK_CLUSTER)


def _compute_relevance_score(
    paper: NormalizedPaper,
    query_embedding: List[float] = None,
    paper_embeddings: Dict[str, List[float]] = None,
) -> float:
    """
    Compute semantic relevance score using cosine similarity.

    Falls back to 0.5 if embeddings not available.
    """

    if not query_embedding or not paper_embeddings:
        return 0.5  # Default score

    paper_embedding = paper_embeddings.get(paper.paper_id)
    if not paper_embedding:
        return 0.5

    # Cosine similarity
    similarity = _cosine_similarity(query_embedding, paper_embedding)

    # Normalize to 0-1 range (cosine is -1 to 1)
    return (similarity + 1) / 2


def _compute_recency_score(paper: NormalizedPaper) -> float:
    """
    Compute recency score based on publication year.

    Uses exponential decay: more recent = higher score.
    """

    if not paper.year:
        return 0.5  # Default for unknown year

    current_year = datetime.utcnow().year
    years_old = current_year - paper.year

    # Exponential decay: score = exp(-years_old / 5)
    # Half-life of 5 years
    score = np.exp(-years_old / 5.0)

    return min(max(score, 0.0), 1.0)  # Clamp to [0, 1]


def _compute_citation_score(paper: NormalizedPaper, all_papers: List[NormalizedPaper]) -> float:
    """
    Compute citation score normalized by max citations in dataset.
    """

    if paper.citations == 0:
        return 0.0

    # Get max citations in this batch
    max_citations = max((p.citations for p in all_papers), default=1)

    if max_citations == 0:
        return 0.0

    # Normalize using log scale (reduces impact of outliers)
    score = np.log1p(paper.citations) / np.log1p(max_citations)

    return min(max(score, 0.0), 1.0)


def _cosine_similarity(vec1: List[float], vec2: List[float]) -> float:
    """Compute cosine similarity between two vectors"""

    a = np.array(vec1)
    b = np.array(vec2)

    dot_product = np.dot(a, b)
    norm_a = np.linalg.norm(a)
    norm_b = np.linalg.norm(b)

    if norm_a == 0 or norm_b == 0:
        return 0.0

    return dot_product / (norm_a * norm_b)
