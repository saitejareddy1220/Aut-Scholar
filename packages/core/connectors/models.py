"""Normalized paper data model for API responses"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class Author(BaseModel):
    """Author information"""

    name: str
    affiliation: Optional[str] = None


class NormalizedPaper(BaseModel):
    """
    Normalized paper object that standardizes responses from different APIs.
    Maps to the database Paper model but includes additional metadata.
    """

    # Core identifiers
    paper_id: str = Field(..., description="Unique identifier from source API")
    source: str = Field(..., description="Source API: arxiv, semantic_scholar")

    # Core metadata
    title: str
    abstract: Optional[str] = None
    authors: List[Author] = Field(default_factory=list)

    # Publication info
    year: Optional[int] = None
    venue: Optional[str] = Field(None, description="Conference or journal name")
    doi: Optional[str] = None
    url: Optional[str] = None

    # Metrics
    citations: int = Field(0, description="Number of citations")

    # Dates
    published_date: Optional[datetime] = None
    updated_date: Optional[datetime] = None

    # Raw data
    raw_json: Dict[str, Any] = Field(default_factory=dict, description="Original API response")

    class Config:
        json_schema_extra = {
            "example": {
                "paper_id": "2301.12345",
                "source": "arxiv",
                "title": "Quantum Key Distribution",
                "abstract": "We present...",
                "authors": [{"name": "Alice Smith"}],
                "year": 2023,
                "venue": "arXiv",
                "citations": 0,
                "url": "https://arxiv.org/abs/2301.12345",
            }
        }

    def to_db_dict(self) -> dict:
        """Convert to database Paper model dict"""
        return {
            "title": self.title,
            "abstract": self.abstract,
            "url": self.url,
            "year": self.year,
            "venue": self.venue,
            "doi": self.doi,
            "source": self.source,
            "citations": self.citations,
            "raw_json": self.raw_json,
        }
