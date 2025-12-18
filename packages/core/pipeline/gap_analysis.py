"""Gap analysis stage: identify missing research areas"""

import logging
from datetime import datetime
from typing import List

from packages.core.pipeline.base import PipelineContext, PipelineError, PipelineStage
from packages.core.pipeline.cluster import PaperCluster
from packages.core.providers import BaseProvider

logger = logging.getLogger(__name__)


class ResearchGap:
    """Identified gap in research coverage"""

    def __init__(
        self,
        topic: str,
        description: str,
        related_cluster_ids: List[int] = None,
        confidence: float = 0.0,
    ):
        self.topic = topic
        self.description = description
        self.related_cluster_ids = related_cluster_ids or []
        self.confidence = confidence


async def analyze_gaps(
    context: PipelineContext,
    clusters: List[PaperCluster],
    provider: BaseProvider,
) -> List[ResearchGap]:
    """
    Compare clusters to research plan and identify gaps.

    Args:
        context: Pipeline context
        clusters: List of paper clusters
        provider: Model provider for gap analysis

    Returns:
        List of ResearchGap objects

    Raises:
        PipelineError: On gap analysis failure
    """

    context.set_stage(PipelineStage.RANK_CLUSTER)
    stage_start = datetime.utcnow()

    try:
        gaps = []

        # Get research plan queries/focus areas
        if not context.research_plan:
            logger.warning(f"[Run {context.run_id}] No research plan for gap analysis")
            return gaps

        expected_topics = context.research_plan.search_queries + context.research_plan.focus_areas

        if not expected_topics:
            logger.warning(f"[Run {context.run_id}] No topics in research plan")
            return gaps

        # Get covered topics from clusters
        covered_topics = []
        for cluster in clusters:
            if cluster.summary:
                covered_topics.append(cluster.summary)

        # Identify gaps
        for expected_topic in expected_topics:
            # Check if topic is covered by any cluster
            is_covered = await _is_topic_covered(
                expected_topic,
                covered_topics,
                provider,
            )

            if not is_covered:
                gap = ResearchGap(
                    topic=expected_topic,
                    description=f"No or limited coverage of '{expected_topic}' in discovered papers",  # noqa: E501
                    confidence=0.7,  # Medium confidence
                )
                gaps.append(gap)

        # Record metrics
        duration = (datetime.utcnow() - stage_start).total_seconds()
        context.add_metric("gap_analysis", "gaps_identified", len(gaps), "gaps")
        context.add_metric("gap_analysis", "topics_analyzed", len(expected_topics), "topics")
        context.add_metric(
            "gap_analysis",
            "coverage_ratio",
            1.0 - (len(gaps) / len(expected_topics)) if expected_topics else 0,
            "ratio",
        )
        context.add_metric("gap_analysis", "duration", duration, "seconds")

        logger.info(
            f"[Run {context.run_id}] Gap analysis complete: "
            f"{len(gaps)} gaps identified from {len(expected_topics)} expected topics"
        )

        context.gaps = gaps
        return gaps

    except Exception as e:
        logger.error(f"[Run {context.run_id}] Gap analysis failed: {e}")
        raise PipelineError(f"Gap analysis failed: {e}", stage=PipelineStage.RANK_CLUSTER)


async def _is_topic_covered(
    topic: str,
    covered_topics: List[str],
    provider: BaseProvider,
) -> bool:
    """
    Check if a topic is covered by existing clusters.

    Uses zero-shot classification to determine relevance.
    """

    if not covered_topics:
        return False

    try:
        # Combine covered topics into single text
        covered_text = "\n".join(covered_topics[:5])  # Limit to avoid too long text

        # Classify if the covered text relates to the topic
        result = await provider.classify(
            text=covered_text,
            labels=["related_to_topic", "not_related_to_topic"],
        )

        # Consider covered if "related" score > 0.6
        return result.all_scores.get("related_to_topic", 0.0) > 0.6

    except Exception as e:
        logger.warning(f"Failed to check topic coverage: {e}")
        # Conservative: assume not covered if classification fails
        return False
