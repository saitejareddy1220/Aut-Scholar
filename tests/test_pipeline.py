"""Tests for pipeline stages with mocks (no Docker required)"""

from unittest.mock import AsyncMock

import pytest

from packages.core.connectors import NormalizedPaper
from packages.core.connectors.models import Author
from packages.core.pipeline.base import PipelineContext, PipelineStage
from packages.core.pipeline.discover import discover_papers
from packages.core.pipeline.rank import RankedPaper, rank_papers

pytestmark = pytest.mark.unit  # Mark all tests as unit tests


@pytest.fixture
def pipeline_context():
    """Create a pipeline context for testing"""
    return PipelineContext(run_id=1)


@pytest.fixture
def sample_papers():
    """Create sample papers for testing"""
    return [
        NormalizedPaper(
            paper_id="1",
            title="Paper 1",
            abstract="Abstract 1",
            year=2023,
            citations=100,
            authors=[Author(name="Author 1")],
            source="arxiv",
        ),
        NormalizedPaper(
            paper_id="2",
            title="Paper 2",
            abstract="Abstract 2",
            year=2022,
            citations=50,
            authors=[Author(name="Author 2")],
            source="semantic_scholar",
        ),
    ]


@pytest.mark.asyncio
async def test_discover_papers(pipeline_context, sample_papers):
    """Test paper discovery with mocked connectors"""
    mock_arxiv = AsyncMock()
    mock_arxiv.search.return_value = sample_papers[:1]
    mock_arxiv.close = AsyncMock()

    mock_s2 = AsyncMock()
    mock_s2.search.return_value = sample_papers[1:]
    mock_s2.close = AsyncMock()

    papers = await discover_papers(
        context=pipeline_context,
        search_queries=["test query"],
        sources=["arxiv", "semantic_scholar"],
        max_papers_per_query=10,
        arxiv_connector=mock_arxiv,
        s2_connector=mock_s2,
    )

    assert len(papers) == 2
    assert papers[0].paper_id == "1"
    assert papers[1].paper_id == "2"
    assert pipeline_context.current_stage == PipelineStage.RETRIEVE


@pytest.mark.asyncio
async def test_discover_papers_deduplication(pipeline_context):
    """Test deduplication by DOI and title"""
    duplicate_papers = [
        NormalizedPaper(
            paper_id="1",
            title="Same Title",
            doi="10.1234/5678",
            year=2023,
            citations=100,
            authors=[Author(name="Author 1")],
            source="arxiv",
        ),
        NormalizedPaper(
            paper_id="2",
            title="Same Title",  # Duplicate by title
            year=2023,
            citations=50,
            authors=[Author(name="Author 2")],
            source="semantic_scholar",
        ),
    ]

    mock_connector = AsyncMock()
    mock_connector.search.return_value = duplicate_papers
    mock_connector.close = AsyncMock()

    papers = await discover_papers(
        context=pipeline_context,
        search_queries=["test"],
        sources=["arxiv"],
        arxiv_connector=mock_connector,
    )

    # Should deduplicate to 1 paper
    assert len(papers) == 1


@pytest.mark.asyncio
async def test_rank_papers(pipeline_context, sample_papers):
    """Test paper ranking"""
    ranked = await rank_papers(
        context=pipeline_context,
        papers=sample_papers,
    )

    assert len(ranked) == 2
    assert all(isinstance(p, RankedPaper) for p in ranked)
    assert all(p.final_score > 0 for p in ranked)

    # Higher citations should rank higher
    assert ranked[0].paper.citations >= ranked[1].paper.citations


@pytest.mark.asyncio
async def test_rank_papers_with_embeddings(pipeline_context, sample_papers):
    """Test ranking with embeddings for semantic relevance"""
    query_embedding = [0.1] * 768
    paper_embeddings = {
        "1": [0.1] * 768,  # Perfect match
        "2": [0.5] * 768,  # Different embedding
    }

    ranked = await rank_papers(
        pipeline_context, sample_papers, query_embedding, paper_embeddings
    )

    # Paper 1 should have higher or equal relevance score (cosine similarity)
    assert ranked[0].relevance_score >= ranked[1].relevance_score
