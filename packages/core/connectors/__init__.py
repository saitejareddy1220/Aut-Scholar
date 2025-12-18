"""Connectors package initialization"""

from packages.core.connectors.arxiv_client import ArxivConnector
from packages.core.connectors.base import BaseConnector, ConnectorError, RateLimitError
from packages.core.connectors.models import Author, NormalizedPaper
from packages.core.connectors.semantic_scholar_client import SemanticScholarConnector

__all__ = [
    "NormalizedPaper",
    "Author",
    "BaseConnector",
    "ConnectorError",
    "RateLimitError",
    "ArxivConnector",
    "SemanticScholarConnector",
]
