"""Metrics tracking module for pipeline performance"""

import time
from contextlib import contextmanager
from typing import Any, Dict, List


class MetricsTracker:
    """
    Track metrics for a research run.

    Records counts, latencies, cache hits, and quality metrics.
    """

    def __init__(self, run_id: int):
        self.run_id = run_id
        self.metrics: Dict[str, Any] = {}
        self.stage_timers: Dict[str, float] = {}

        # Cache tracking
        self.cache_hits = 0
        self.cache_misses = 0

        # LLM tracking
        self.llm_calls: List[float] = []

        # Compression tracking
        self.total_source_tokens = 0
        self.total_summary_tokens = 0

    @contextmanager
    def stage_timer(self, stage_name: str):
        """Context manager for timing a pipeline stage"""
        start = time.time()
        try:
            yield
        finally:
            duration = time.time() - start
            self.metrics[f"{stage_name}_seconds"] = round(duration, 2)
            self.stage_timers[stage_name] = duration

    def record_count(self, name: str, value: int):
        """Record a count metric"""
        self.metrics[f"{name}_count"] = value

    def record_cache_hit(self):
        """Record a cache hit"""
        self.cache_hits += 1

    def record_cache_miss(self):
        """Record a cache miss"""
        self.cache_misses += 1

    def record_llm_call(self, latency_ms: float):
        """Record an LLM call latency"""
        self.llm_calls.append(latency_ms)

    def record_compression(self, source_tokens: int, summary_tokens: int):
        """Record text compression for summary"""
        self.total_source_tokens += source_tokens
        self.total_summary_tokens += summary_tokens

    def finalize(self) -> Dict[str, Any]:
        """Compute final metrics and return all"""

        # Cache hit rate
        total_cache_ops = self.cache_hits + self.cache_misses
        if total_cache_ops > 0:
            self.metrics["cache_hit_rate"] = round(self.cache_hits / total_cache_ops, 3)
        else:
            self.metrics["cache_hit_rate"] = 0.0

        # Average LLM latency
        if self.llm_calls:
            self.metrics["avg_llm_latency_ms"] = round(sum(self.llm_calls) / len(self.llm_calls), 2)
            self.metrics["llm_calls_count"] = len(self.llm_calls)
        else:
            self.metrics["avg_llm_latency_ms"] = 0.0
            self.metrics["llm_calls_count"] = 0

        # Compression ratio
        if self.total_source_tokens > 0:
            self.metrics["summary_compression_ratio"] = round(
                self.total_summary_tokens / self.total_source_tokens, 3
            )
        else:
            self.metrics["summary_compression_ratio"] = 0.0

        # Total pipeline time
        if self.stage_timers:
            self.metrics["pipeline_total_seconds"] = round(sum(self.stage_timers.values()), 2)

        return self.metrics
