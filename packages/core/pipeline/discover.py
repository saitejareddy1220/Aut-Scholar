"""Discovery stage: fetch and deduplicate papers"""

import logging
from datetime import datetime
from typing import List, Set

from packages.core.connectors import ArxivConnector, NormalizedPaper, SemanticScholarConnector
from packages.core.pipeline.base import PipelineContext, PipelineError, PipelineStage

logger = logging.getLogger(__name__)


async def discover_papers(
    context: PipelineContext,
    search_queries: List[str],
    sources: List[str],
    max_papers_per_query: int = 20,
    arxiv_connector: ArxivConnector = None,
    s2_connector: SemanticScholarConnector = None,
) -> List[NormalizedPaper]:
    """
    Discover papers from multiple sources and deduplicate.

    Args:
        context: Pipeline context
        search_queries: List of search queries
        sources: List of sources to search (arxiv, semantic_scholar)
        max_papers_per_query: Max papers per query
        arxiv_connector: Optional ArxivConnector instance
        s2_connector: Optional SemanticScholarConnector instance

    Returns:
        List of deduplicated papers

    Raises:
        PipelineError: On discovery failure
    """

    context.set_stage(PipelineStage.RETRIEVE)

    all_papers: List[NormalizedPaper] = []
    seen_dois: Set[str] = set()
    seen_titles: Set[str] = set()

    stage_start = datetime.utcnow()

    try:
        # Initialize connectors if not provided
        own_arxiv = False
        own_s2 = False

        if \"arxiv" in sources and not arxiv_connector:
            from packages.core.config import settings
            arxiv_connector = ArxivConnector(
                redis_client=None,
                min_request_interval=settings.arxiv_min_interval_seconds
            )
            own_arxiv = True

        if "semantic_scholar" in sources and not s2_connector:
            from packages.core.config import settings
            s2_connector = SemanticScholarConnector(
                redis_client=None,
                min_request_interval=settings.semscholar_min_interval_seconds
            )
            own_s2 = True

        # Fetch from each source
        for query in search_queries:
            logger.info(f"[Run {context.run_id}] Searching: {query}")

            # arXiv
            if "arxiv" in sources and arxiv_connector:
                try:
                    papers = await arxiv_connector.search(query, max_results=max_papers_per_query)
                    all_papers.extend(papers)
                    context.add_metric("discover", f"arxiv_{query[:20]}", len(papers), "papers")
                except Exception as e:
                    logger.warning(f"arXiv search failed for '{query}': {e}")

            # Semantic Scholar
            if "semantic_scholar" in sources and s2_connector:
                try:
                    papers = await s2_connector.search(query, max_results=max_papers_per_query)
                    all_papers.extend(papers)
                    context.add_metric("discover", f"s2_{query[:20]}", len(papers), "papers")
                except Exception as e:
                    logger.warning(f"Semantic Scholar search failed for '{query}': {e}")

        # Close connectors if we created them
        if own_arxiv:
            await arxiv_connector.close()
        if own_s2:
            await s2_connector.close()

        # Deduplicate
        deduped_papers = _deduplicate_papers(all_papers, seen_dois, seen_titles)

        # Record metrics
        duration = (datetime.utcnow() - stage_start).total_seconds()
        context.add_metric("discover", "total_papers", len(all_papers), "papers")
        context.add_metric("discover", "unique_papers", len(deduped_papers), "papers")
        context.add_metric(
            "discover", "duplicates_removed", len(all_papers) - len(deduped_papers), "papers"
        )
        context.add_metric("discover", "duration", duration, "seconds")

        logger.info(
            f"[Run {context.run_id}] Discovered {len(deduped_papers)} unique papers "
            f"({len(all_papers)} total, {len(all_papers) - len(deduped_papers)} duplicates)"
        )

        context.papers = deduped_papers
        return deduped_papers

    except Exception as e:
        logger.error(f"[Run {context.run_id}] Discovery failed: {e}")
        raise PipelineError(f"Discovery failed: {e}", stage=PipelineStage.RETRIEVE)


def _deduplicate_papers(
    papers: List[NormalizedPaper],
    seen_dois: Set[str],
    seen_titles: Set[str],
) -> List[NormalizedPaper]:
    """
    Deduplicate papers by DOI and title.

    Priority:
    1. DOI match (exact)
    2. Title match (normalized: lowercase, strip whitespace)

    Args:
        papers: List of papers
        seen_dois: Set to track seen DOIs
        seen_titles: Set to track seen titles

    Returns:
        Deduplicated list
    """

    unique_papers = []

    for paper in papers:
        # Normalize title for comparison
        title_norm = paper.title.lower().strip() if paper.title else ""

        # Check DOI
        if paper.doi:
            if paper.doi in seen_dois:
                continue  # Duplicate
            seen_dois.add(paper.doi)

        # Check title
        if title_norm:
            if title_norm in seen_titles:
                continue  # Duplicate
            seen_titles.add(title_norm)

        unique_papers.append(paper)

    return unique_papers
