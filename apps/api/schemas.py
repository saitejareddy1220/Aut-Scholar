"""Pydantic schemas for API requests and responses"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator

# =============== Common Schemas ===============


class ErrorResponse(BaseModel):
    """Standard error response"""

    error: str
    detail: str | None = None
    status_code: int

    class Config:
        json_schema_extra = {
            "example": {
                "error": "Not Found",
                "detail": "Research run with id 123 not found",
                "status_code": 404,
            }
        }


# =============== Run Creation ===============


class CreateRunRequest(BaseModel):
    """Request to create a new research run"""

    goal: str = Field(
        min_length=10,
        max_length=500,
        description="Research question or objective",
    )
    max_papers: int = Field(20, ge=1, le=100, description="Maximum number of papers to retrieve")
    sources: List[str] = Field(
        default=["arxiv", "semantic_scholar"], description="Data sources to search"
    )
    focus_areas: List[str] = Field(
        default_factory=list, description="Specific focus areas or topics"
    )
    date_range: Optional[Dict[str, int]] = Field(
        None, description="Date range filter (e.g., {'start': 2020, 'end': 2024})"
    )

    @field_validator("sources")
    @classmethod
    def validate_sources(cls, v):
        valid_sources = {"arxiv", "semantic_scholar"}
        for source in v:
            if source not in valid_sources:
                raise ValueError(f"Invalid source: {source}. Must be one of {valid_sources}")
        return v


class CreateRunResponse(BaseModel):
    """Response after creating a run"""

    run_id: int
    status: str
    message: str
    celery_task_id: str

    class Config:
        json_schema_extra = {
            "example": {
                "run_id": 42,
                "status": "pending",
                "message": "Research run created and queued for processing",
                "celery_task_id": "abc-123-def-456",
            }
        }


# =============== Run Status ===============


class RunMetricSummary(BaseModel):
    """Summary of key metrics for a run"""

    # Paper counts
    papers_discovered: int = 0  # ADDED: Required by /runs/{id} endpoint
    papers_fetched: int = 0
    papers_deduped: int = 0
    papers_ranked: int = 0
    papers_tagged: int = 0
    clusters_created: int = 0
    gaps_identified: int = 0

    # Timing (seconds)
    pipeline_total_seconds: Optional[float] = None
    discover_seconds: Optional[float] = None
    rank_seconds: Optional[float] = None
    tag_seconds: Optional[float] = None
    cluster_seconds: Optional[float] = None
    gap_analysis_seconds: Optional[float] = None

    # Cache metrics
    cache_hit_rate: Optional[float] = None

    # LLM metrics
    avg_llm_latency_ms: Optional[float] = None
    llm_calls_count: Optional[int] = None

    # Compression metrics
    summary_compression_ratio: Optional[float] = None


class RunStatusResponse(BaseModel):
    """Detailed run status with progress and metrics"""

    run_id: int
    goal: str
    status: str
    progress: float = Field(ge=0.0, le=100.0)
    created_at: datetime
    updated_at: datetime
    config: Optional[Dict[str, Any]] = None
    celery_task_id: Optional[str] = None
    celery_state: Optional[str] = None
    metrics: Optional[RunMetricSummary] = None

    class Config:
        json_schema_extra = {
            "example": {
                "run_id": 42,
                "goal": "Survey quantum computing for cryptography",
                "status": "running",
                "progress": 65.0,
                "created_at": "2024-01-15T10:30:00Z",
                "updated_at": "2024-01-15T10:32:00Z",
                "celery_state": "PROGRESS",
                "metrics": {
                    "papers_discovered": 45,
                    "papers_ranked": 45,
                    "papers_tagged": 20,
                    "clusters_created": 5,
                    "gaps_identified": 3,
                },
            }
        }


# =============== Papers ===============


class PaperAuthor(BaseModel):
    """Paper author information"""

    name: str
    
    @classmethod
    def from_any(cls, author):
        """Handle both string and dict formats"""
        if isinstance(author, str):
            return cls(name=author)
        elif isinstance(author, dict):
            return cls(name=author.get('name', 'Unknown'))
        else:
            return cls(name=str(author))


class PaperResponse(BaseModel):
    """Paper with ranking information"""

    paper_id: str
    title: str
    abstract: Optional[str] = None
    authors: List[PaperAuthor] = []
    year: Optional[int] = None
    venue: Optional[str] = None
    url: Optional[str] = None
    citations: int = 0
    relevance_score: Optional[float] = None
    recency_score: Optional[float] = None
    citation_score: Optional[float] = None
    final_score: Optional[float] = None
    tags: Optional[List[str]] = None


class PaginatedPapersResponse(BaseModel):
    """Paginated list of papers"""

    run_id: int
    papers: List[PaperResponse]
    total: int
    page: int
    page_size: int
    total_pages: int

    class Config:
        json_schema_extra = {
            "example": {
                "run_id": 42,
                "papers": [
                    {
                        "paper_id": "2301.12345",
                        "title": "Quantum Key Distribution Methods",
                        "abstract": "We present a novel approach to quantum key distribution using entangled photons.",
                        "year": 2023,
                        "citations": 45,
                        "final_score": 0.87,
                    }
                ],
                "total": 45,
                "page": 1,
                "page_size": 20,
                "total_pages": 3,
            }
        }


# =============== Report ===============


class ReportResponse(BaseModel):
    """Research report in markdown and JSON formats"""

    run_id: int
    markdown: Optional[str] = Field(None, description="Report in markdown format")
    json_data: Optional[Dict[str, Any]] = Field(None, description="Structured report data")
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        json_schema_extra = {
            "example": {
                "run_id": 42,
                "markdown": "# Research Report\n\n## Summary\nFound 45 papers...",
                "json_data": {"total_papers": 45, "top_papers": [{"id": "123", "title": "Example Paper"}]},
            }
        }


# =============== Inquiry ===============


class InquiryAnswerRequest(BaseModel):
    """Answer to an inquiry question"""

    question_id: str
    answer: str = Field(min_length=1, max_length=1000)

    class Config:
        json_schema_extra = {
            "example": {
                "question_id": "clarify_scope_1",
                "answer": "Focus on post-quantum cryptography, specifically lattice-based schemes",
            }
        }


class InquiryAnswerResponse(BaseModel):
    """Response after submitting inquiry answer"""

    run_id: int
    message: str
    refine_task_id: Optional[str] = Field(None, description="Celery task ID for refinement process")

    class Config:
        json_schema_extra = {
            "example": {
                "run_id": 42,
                "message": "Answer recorded. Refinement process started.",
                "refine_task_id": "xyz-789-abc-012",
            }
        }
