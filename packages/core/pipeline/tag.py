"""Tagging stage: classify papers into topic labels"""

import logging
from datetime import datetime
from typing import Dict, List

from packages.core.pipeline.base import PipelineContext, PipelineError, PipelineStage
from packages.core.pipeline.rank import RankedPaper
from packages.core.providers import BaseProvider

logger = logging.getLogger(__name__)


class TaggedPaper:
    """Paper with topic tags"""

    def __init__(
        self,
        ranked_paper: RankedPaper,
        primary_tag: str,
        tag_confidence: float,
        all_tag_scores: Dict[str, float] = None,
    ):
        self.ranked_paper = ranked_paper
        self.primary_tag = primary_tag
        self.tag_confidence = tag_confidence
        self.all_tag_scores = all_tag_scores or {}


async def tag_papers(
    context: PipelineContext,
    ranked_papers: List[RankedPaper],
    provider: BaseProvider,
    labels: List[str] = None,
) -> List[TaggedPaper]:
    """
    Classify papers into topic labels using zero-shot classification.

    Args:
        context: Pipeline context
        ranked_papers: List of ranked papers
        provider: Model provider for classification
        labels: List of topic labels (default: auto-generate from research plan)

    Returns:
        List of TaggedPaper objects

    Raises:
        PipelineError: On tagging failure
    """

    context.set_stage(PipelineStage.CLASSIFY)
    stage_start = datetime.utcnow()

    try:
        # Default labels if not provided
        if not labels:
            labels = _get_default_labels(context)

        logger.info(f"[Run {context.run_id}] Tagging with labels: {labels}")

        tagged_papers = []
        label_counts = {label: 0 for label in labels}

        for ranked_paper in ranked_papers:
            # Use abstract or title for classification
            text = ranked_paper.paper.abstract or ranked_paper.paper.title or ""

            if not text:
                # Skip papers without text
                logger.warning(f"Paper {ranked_paper.paper.paper_id} has no text for tagging")
                continue

            # Classify
            try:
                result = await provider.classify(text, labels)

                tagged_paper = TaggedPaper(
                    ranked_paper=ranked_paper,
                    primary_tag=result.label,
                    tag_confidence=result.score,
                    all_tag_scores=result.all_scores,
                )

                tagged_papers.append(tagged_paper)
                label_counts[result.label] += 1

            except Exception as e:
                logger.warning(f"Failed to tag paper {ranked_paper.paper.paper_id}: {e}")
                continue

        # Record metrics
        duration = (datetime.utcnow() - stage_start).total_seconds()
        context.add_metric("tag", "papers_tagged", len(tagged_papers), "papers")
        context.add_metric("tag", "unique_labels", len(labels), "labels")
        context.add_metric("tag", "duration", duration, "seconds")

        # Record label distribution
        for label, count in label_counts.items():
            context.add_metric("tag", f"label_{label}", count, "papers")

        logger.info(
            f"[Run {context.run_id}] Tagged {len(tagged_papers)} papers "
            f"with {len(labels)} labels. Distribution: {label_counts}"
        )

        context.tagged_papers = tagged_papers
        return tagged_papers

    except Exception as e:
        logger.error(f"[Run {context.run_id}] Tagging failed: {e}")
        raise PipelineError(f"Tagging failed: {e}", stage=PipelineStage.CLASSIFY)


def _get_default_labels(context: PipelineContext) -> List[str]:
    """Generate default labels from research plan"""

    if context.research_plan and context.research_plan.focus_areas:
        return context.research_plan.focus_areas[:10]  # Limit to 10

    # Fallback generic labels
    return [
        "methodology",
        "application",
        "theory",
        "survey",
        "experimental",
    ]
