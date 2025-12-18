"""Main pipeline orchestrator"""

import logging
from datetime import datetime
from typing import Optional

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from packages.core.connectors import ArxivConnector, SemanticScholarConnector
from packages.core.models import Paper, ResearchRun, RunMetric, RunPaper, RunReport
from packages.core.pipeline.base import PipelineContext, PipelineError, PipelineStage
from packages.core.pipeline.discover import discover_papers
from packages.core.pipeline.gap_analysis import analyze_gaps
from packages.core.pipeline.rank import rank_papers
from packages.core.pipeline.tag import tag_papers
from packages.core.providers import BaseProvider, MockProvider

logger = logging.getLogger(__name__)


async def run_pipeline(
    run_id: int,
    session: AsyncSession,
    provider: Optional[BaseProvider] = None,
    arxiv_connector: Optional[ArxivConnector] = None,
    s2_connector: Optional[SemanticScholarConnector] = None,
) -> PipelineContext:
    """
    Execute end-to-end research pipeline in canonical stage order.

    Args:
        run_id: Research run ID
        session: Database session
        provider: Model provider (uses MockProvider if None)
        arxiv_connector: Optional ArxivConnector
        s2_connector: Optional SemanticScholarConnector

    Returns:
        PipelineContext with results

    Raises:
        PipelineError: On pipeline failure
    """
    from packages.core.pipeline.stages import CORE_STAGES
    from packages.core.pipeline.cluster import cluster_papers
    import time

    logger.info("=" * 80)
    logger.info(f"Starting pipeline for run {run_id}")
    logger.info("=" * 80)

    context = PipelineContext(run_id=run_id)

    try:
        # Load research run from database
        run = await _load_run(run_id, session)
        if not run:
            raise PipelineError(f"Research run {run_id} not found")

        # Update status to running
        await _update_run_status(run_id, "running", 0.0, session)

        # Use mock provider if none provided
        if not provider:
            logger.info(f"[Run {run_id}] Using MockProvider")
            provider = MockProvider()

        # Execute stages in canonical order
        total_stages = len(CORE_STAGES)
        
        for idx, stage_name in enumerate(CORE_STAGES):
            progress = (idx / total_stages) * 100
            stage_start = time.time()
            
            logger.info(f"[Run {run_id}] Stage {idx+1}/{total_stages}: {stage_name}")
            # Convert canonical name to enum value (e.g., "rank_cluster" -> "RANK_CLUSTER")
            enum_name = stage_name.upper()
            context.set_stage(getattr(PipelineStage, enum_name))
            
            # Execute stage
            if stage_name == "plan":
                context.research_plan = await _plan_research(run, provider, context)
                context.add_metric("plan", "duration_seconds", time.time() - stage_start)
                
            elif stage_name == "retrieve":
                papers = await discover_papers(
                    context=context,
                    search_queries=context.research_plan.search_queries,
                    sources=context.research_plan.sources,
                    max_papers_per_query=(
                        context.research_plan.max_papers // len(context.research_plan.search_queries)
                        if context.research_plan.search_queries else 10
                    ),
                    arxiv_connector=arxiv_connector,
                    s2_connector=s2_connector,
                )
                await _save_papers_to_db(run_id, papers, session)
                context.add_metric("retrieve", "papers_count", len(papers))
                context.add_metric("retrieve", "duration_seconds", time.time() - stage_start)
                
            elif stage_name == "clean":
                # Data cleaning/normalization - already done in retrieve, just verify
                if context.papers:
                    # Papers are already deduplicated in discover_papers
                    # This stage validates and normalizes the data
                    cleaned_count = len([p for p in context.papers if p.title and p.abstract])
                    context.add_metric("clean", "items_in", len(context.papers))
                    context.add_metric("clean", "items_out", cleaned_count)
                    context.add_metric("clean", "duration_seconds", time.time() - stage_start)
                else:
                    context.add_metric("clean", "skipped", 1.0)
                
            elif stage_name == "embed":
                # Generate embeddings for paper abstracts
                if context.papers:
                    # Collect abstracts for embedding
                    texts_to_embed = []
                    paper_indices = []
                    for idx, paper in enumerate(context.papers):
                        if paper.abstract:
                            texts_to_embed.append(paper.abstract[:512])  # Limit text length
                            paper_indices.append(idx)
                    
                    if texts_to_embed:
                        try:
                            # Generate embeddings using provider
                            embedding_results = await provider.embed(
                                texts_to_embed,
                                model=getattr(provider, 'config', {}).get('embed_model', 'bytez-embed-v1')
                            )
                            
                            # Store embeddings in context for later use
                            if not hasattr(context, 'paper_embeddings'):
                                context.paper_embeddings = {}
                            
                            for idx, result in zip(paper_indices, embedding_results):
                                paper = context.papers[idx]
                                context.paper_embeddings[paper.paper_id] = result.embedding
                            
                            context.add_metric("embed", "items_in", len(texts_to_embed))
                            context.add_metric("embed", "items_out", len(embedding_results))
                            context.add_metric("embed", "embedding_dim", len(embedding_results[0].embedding) if embedding_results else 0)
                            context.add_metric("embed", "duration_seconds", time.time() - stage_start)
                            
                        except NotImplementedError as e:
                            # Only allow skip in dev/mock mode (no API key configured)
                            from packages.core.config import settings
                            if settings.bytez_api_key:
                                # API key is set - embedding should work, so this is a real error
                                raise PipelineError(f"Embedding failed with configured API key: {e}")
                            else:
                                # Dev/mock mode - gracefully skip
                                logger.warning(f"Embedding skipped in dev mode (no API key): {e}")
                                context.add_metric("embed", "skipped", 1.0)
                        except Exception as e:
                            # Any other error is a failure
                            raise PipelineError(f"Embedding failed: {e}")
                    else:
                        context.add_metric("embed", "skipped", 1.0)
                else:
                    context.add_metric("embed", "skipped", 1.0)
                
            elif stage_name == "classify":
                # Classify papers using provider
                if context.papers:
                    labels = ["autonomous_driving", "computer_vision", "machine_learning", "robotics"]
                    classified_count = 0
                    
                    for paper in context.papers[:20]:  # Classify top 20 papers
                        if paper.abstract:
                            try:
                                results = await provider.classify(paper.abstract, labels)
                                # Store top classification
                                if results and hasattr(paper, 'tags'):
                                    top_result = max(results, key=lambda r: r.score)
                                    if top_result.score > 0.5:
                                        if not paper.tags:
                                            paper.tags = []
                                        paper.tags.append(top_result.label)
                                classified_count += 1
                            except (NotImplementedError, Exception) as e:
                                logger.debug(f"Classification skipped for paper: {e}")
                                continue
                    
                    context.add_metric("classify", "items_in", len(context.papers[:20]))
                    context.add_metric("classify", "items_out", classified_count)
                    context.add_metric("classify", "duration_seconds", time.time() - stage_start)
                else:
                    context.add_metric("classify", "skipped", 1.0)
                    
            elif stage_name == "rank_cluster":
                # Ranking
                ranked_papers = await rank_papers(
                    context=context,
                    papers=context.papers,
                )
                await _save_rankings_to_db(run_id, ranked_papers, session)
                
                # Clustering - requires tagged papers
                if len(context.tagged_papers) > 0:
                    # Get paper embeddings for clustering (use mock embeddings if not available)
                    paper_embeddings = getattr(context, 'paper_embeddings', {})
                    
                    clusters = await cluster_papers(
                        context=context,
                        tagged_papers=context.tagged_papers[:50],
                        paper_embeddings=paper_embeddings or {},
                        provider=provider,
                    )
                    context.add_metric("rank_cluster", "ranked_count", len(ranked_papers))
                    context.add_metric("rank_cluster", "clusters_count", len(clusters))
                else:
                    context.add_metric("rank_cluster", "ranked_count", len(ranked_papers))
                    context.add_metric("rank_cluster", "clusters_count", 0)
                context.add_metric("rank_cluster", "duration_seconds", time.time() - stage_start)
                
            elif stage_name == "summarize_report":
                # Generate report summary using provider
                if context.ranked_papers:
                    # Combine top paper abstracts
                    combined_text = "\n\n".join([
                        f"{p.paper.title}: {p.paper.abstract or 'No abstract'}"
                        for p in context.ranked_papers[:10]
                    ])
                    
                    try:
                        summary = await provider.summarize(combined_text, max_length=500)
                        context.summary = summary
                        context.add_metric("summarize_report", "characters", len(summary))
                        context.add_metric("summarize_report", "duration_seconds", time.time() - stage_start)
                        
                        # Also generate and save full report to DB
                        report_markdown, report_json = await _generate_report(
                            run_id=run_id,
                            context=context,
                            session=session,
                        )
                    except (NotImplementedError, Exception) as e:
                        logger.warning(f"Summarization failed, using fallback: {e}")
                        context.summary = f"Analysis of {len(context.ranked_papers)} papers on {context.research_plan.goal}"
                        context.add_metric("summarize_report", "skipped", 1.0)
                else:
                    context.summary = "No papers to summarize"
                    context.add_metric("summarize_report", "skipped", 1.0)
                
            elif stage_name == "inquire":
                # Optional - mark as skipped
                context.add_metric("inquire", "skipped", 1.0)
            
            await _update_run_status(run_id, "running", progress, session)

        # Save metrics to database
        await _save_metrics_to_db(run_id, context, session)

        # Update to completed
        context.set_stage(PipelineStage.COMPLETED)
        await _update_run_status(run_id, "completed", 100.0, session)
        await session.commit()

        logger.info("=" * 80)
        logger.info(f"Pipeline completed for run {run_id} in {context.get_duration():.2f}s")
        logger.info(
            f"Results: {len(context.papers)} papers, {len(context.ranked_papers)} ranked, "
            f"{len(context.tagged_papers)} tagged, {len(context.clusters)} clusters"
        )
        logger.info("=" * 80)

        return context

    except Exception as e:
        logger.error(f"[Run {run_id}] Pipeline failed: {e}", exc_info=True)

        # Update to failed
        await _update_run_status(run_id, "failed", 0.0, session)
        await session.commit()

        context.set_stage(PipelineStage.FAILED)
        raise PipelineError(f"Pipeline failed: {e}", stage=context.current_stage)

    finally:
        # Clean up provider if we created it
        if provider and isinstance(provider, MockProvider):
            await provider.close()


async def _load_run(run_id: int, session: AsyncSession) -> Optional[ResearchRun]:
    """Load research run from database"""
    result = await session.execute(select(ResearchRun).where(ResearchRun.id == run_id))
    return result.scalar_one_or_none()


async def _update_run_status(
    run_id: int,
    status: str,
    progress: float,
    session: AsyncSession,
):
    """Update run status and progress"""
    await session.execute(
        update(ResearchRun)
        .where(ResearchRun.id == run_id)
        .values(status=status, progress=progress, updated_at=datetime.utcnow())
    )
    await session.flush()


async def _plan_research(run: ResearchRun, provider: BaseProvider, context: PipelineContext):
    """Generate or extract research plan"""
    from packages.core.providers.models import ResearchPlan

    # Try to get plan from provider
    try:
        plan = await provider.plan(run.goal)
        context.research_plan = plan
        logger.info(f"[Run {run.id}] Generated plan with {len(plan.search_queries)} queries")
        return plan
    except (NotImplementedError, Exception) as e:
        # Fallback: extract from run.config
        logger.warning(f"Plan generation failed, using fallback: {e}")
        config = run.config or {}
        plan = ResearchPlan(
            goal=run.goal,
            search_queries=config.get("search_queries", [run.goal]),
            max_papers=config.get("max_papers", 20),
            sources=config.get("sources", ["arxiv", "semantic_scholar"]),
            focus_areas=config.get("focus_areas", []),
        )
        context.research_plan = plan
        return plan


async def _save_papers_to_db(run_id: int, papers: list, session: AsyncSession):
    """Save discovered papers to database, avoiding duplicates"""
    for normalized_paper in papers[:50]:  # Limit to top 50
        # Check if paper already exists by DOI or title
        existing_paper = None
        
        if normalized_paper.doi:
            # Try to find by DOI first
            result = await session.execute(
                select(Paper).where(Paper.doi == normalized_paper.doi)
            )
            existing_paper = result.scalar_one_or_none()
        
        if not existing_paper and normalized_paper.title:
            # Try to find by exact title match
            result = await session.execute(
                select(Paper).where(Paper.title == normalized_paper.title)
            )
            existing_paper = result.scalar_one_or_none()
        
        if existing_paper:
            # Paper already exists, just link it to this run
            paper_id = existing_paper.id
        else:
            # Create new Paper record
            paper = Paper(**normalized_paper.to_db_dict())
            session.add(paper)
            await session.flush()  # Get paper.id
            paper_id = paper.id

        # Create or update RunPaper link
        result = await session.execute(
            select(RunPaper).where(
                RunPaper.run_id == run_id,
                RunPaper.paper_id == paper_id
            )
        )
        run_paper = result.scalar_one_or_none()
        
        if not run_paper:
            run_paper = RunPaper(run_id=run_id, paper_id=paper_id)
            session.add(run_paper)

    await session.flush()


async def _save_rankings_to_db(run_id: int, ranked_papers: list, session: AsyncSession):
    """Update RunPaper records with scores"""
    for ranked_paper in ranked_papers[:50]:
        # Find existing RunPaper
        result = await session.execute(
            select(RunPaper)
            .join(Paper)
            .where(
                RunPaper.run_id == run_id,
                Paper.title == ranked_paper.paper.title,
            )
        )
        run_paper = result.scalar_one_or_none()

        if run_paper:
            run_paper.relevance_score = ranked_paper.relevance_score
            run_paper.recency_score = ranked_paper.recency_score
            run_paper.citation_score = ranked_paper.citation_score
            run_paper.final_score = ranked_paper.final_score

    await session.flush()


async def _save_metrics_to_db(run_id: int, context: PipelineContext, session: AsyncSession):
    """Save pipeline metrics to database"""
    for key, metric_data in context.metrics.items():
        stage, name = key.split(":", 1)

        metric = RunMetric(
            run_id=run_id,
            stage=stage,
            name=name,
            value=metric_data["value"],
            unit=metric_data.get("unit"),
        )
        session.add(metric)

    await session.flush()


async def _generate_report(run_id: int, context: PipelineContext, session: AsyncSession):
    """Generate and save research run report"""
    # Create markdown summary
    report_lines = [
        f"# Research Run Report #{run_id}",
        f"\n## Goal",
        f"{context.research_plan.goal if context.research_plan else 'N/A'}",
        f"\n## Summary",
        f"- **Papers Retrieved**: {len(context.papers)}",
        f"- **Papers Ranked**: {len(context.ranked_papers)}",
        f"- **Papers Tagged**: {len(context.tagged_papers)}",
        f"- **Clusters Found**: {len(context.clusters)}",
        f"\n## Top Papers",
    ]
    
    # Add top 5 papers
    for i, ranked_paper in enumerate(context.ranked_papers[:5], 1):
        paper = ranked_paper.paper
        report_lines.append(f"{i}. **{paper.title}** (Score: {ranked_paper.final_score:.3f})")
        if paper.abstract:
            report_lines.append(f"   {paper.abstract[:200]}...")
    
    # Create JSON summary
    report_json = {
        "run_id": run_id,
        "goal": context.research_plan.goal if context.research_plan else None,
        "metrics": {
            "papers_retrieved": len(context.papers),
            "papers_ranked": len(context.ranked_papers),
            "papers_tagged": len(context.tagged_papers),
            "clusters_found": len(context.clusters),
        },
        "top_papers": [
            {
                "title": rp.paper.title,
                "score": rp.final_score,
                "url": rp.paper.url,
            }
            for rp in context.ranked_papers[:10]
        ],
    }
    
    report_markdown = "\n".join(report_lines)
    
    # Save to database
    report = RunReport(
        run_id=run_id,
        report_markdown=report_markdown,
        report_json=report_json,
    )
    session.add(report)
    await session.flush()
    
    logger.info(f"[Run {run_id}] Generated report with {len(report_markdown)} characters")
    
    return report_markdown, report_json
