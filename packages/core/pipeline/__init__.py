"""Pipeline package initialization"""

from packages.core.pipeline.base import (
    PipelineContext,
    PipelineError,
    PipelineStage,
)
from packages.core.pipeline.cluster import PaperCluster, cluster_papers
from packages.core.pipeline.discover import discover_papers
from packages.core.pipeline.gap_analysis import ResearchGap, analyze_gaps
from packages.core.pipeline.rank import RankedPaper, rank_papers
from packages.core.pipeline.runner import run_pipeline
from packages.core.pipeline.tag import TaggedPaper, tag_papers

__all__ = [
    "PipelineStage",
    "PipelineError",
    "PipelineContext",
    "discover_papers",
    "rank_papers",
    "RankedPaper",
    "tag_papers",
    "TaggedPaper",
    "cluster_papers",
    "PaperCluster",
    "analyze_gaps",
    "ResearchGap",
    "run_pipeline",
]
