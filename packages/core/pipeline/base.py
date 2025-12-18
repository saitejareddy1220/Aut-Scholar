"""Base pipeline infrastructure"""

import logging
from datetime import datetime
from enum import Enum
from typing import Any, Dict

logger = logging.getLogger(__name__)


class PipelineStage(str, Enum):
    """Pipeline stages in canonical execution order"""
    
    # Canonical stages
    PLAN = "plan"
    RETRIEVE = "retrieve"
    CLEAN = "clean"
    EMBED = "embed"
    CLASSIFY = "classify"
    RANK_CLUSTER = "rank_cluster"
    SUMMARIZE_REPORT = "summarize_report"
    INQUIRE = "inquire"
    
    # Special states
    COMPLETED = "completed"
    FAILED = "failed"


class PipelineError(Exception):
    """Base exception for pipeline errors"""

    def __init__(self, message: str, stage: PipelineStage = None):
        super().__init__(message)
        self.message = message
        self.stage = stage


class PipelineContext:
    """
    Pipeline execution context.
    Holds runtime state and intermediate results.
    """

    def __init__(self, run_id: int):
        self.run_id = run_id
        self.start_time = datetime.utcnow()
        self.current_stage: PipelineStage = PipelineStage.PLAN

        # Intermediate results
        self.research_plan = None
        self.papers = []
        self.ranked_papers = []
        self.tagged_papers = []
        self.clusters = []
        self.gaps = []

        # Metrics
        self.metrics: Dict[str, Any] = {}

    def set_stage(self, stage: PipelineStage):
        """Update current stage"""
        self.current_stage = stage
        logger.info(f"[Run {self.run_id}] Entering stage: {stage.value}")

    def add_metric(self, stage: str, name: str, value: float, unit: str = None):
        """Add a metric for this stage"""
        key = f"{stage}:{name}"
        self.metrics[key] = {
            "value": value,
            "unit": unit,
            "timestamp": datetime.utcnow(),
        }
        logger.info(f"[Run {self.run_id}] Metric {key} = {value} {unit or ''}")

    def get_duration(self) -> float:
        """Get total pipeline duration in seconds"""
        return (datetime.utcnow() - self.start_time).total_seconds()
