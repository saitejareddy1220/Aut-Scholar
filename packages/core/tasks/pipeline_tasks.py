"""Celery tasks for pipeline execution"""

import logging
from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from packages.core.celery_app import celery_app
from packages.core.config import settings
from packages.core.models import ResearchRun
from packages.core.pipeline import PipelineStage, run_pipeline
from packages.core.providers import BytezProvider, MockProvider

logger = logging.getLogger(__name__)


@celery_app.task(bind=True, name="process_run", max_retries=3)
def process_run(self, run_id: int):
    """
    Process a research run asynchronously.

    This task is idempotent - can be safely re-run.

    Args:
        run_id: Research run ID

    Returns:
        Dict with status and result summary
    """

    logger.info(f"Starting Celery task for run {run_id}")

    # Use asyncio to run the async pipeline
    import asyncio

    try:
        result = asyncio.run(_execute_pipeline(run_id, self))
        return result
    except Exception as e:
        logger.error(f"Task failed for run {run_id}: {e}", exc_info=True)

        # Mark run as failed
        asyncio.run(_mark_run_failed(run_id, str(e)))

        # Retry if not max retries
        if self.request.retries < self.max_retries:
            raise self.retry(exc=e, countdown=60)  # Retry after 1 minute

        raise


async def _execute_pipeline(run_id: int, task):
    """Execute the pipeline with progress updates"""

    # Create async engine and session
    engine = create_async_engine(
        settings.database_url.replace("postgresql://", "postgresql+asyncpg://"),
        echo=False,
    )

    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with async_session() as session:
        # Check if run already completed (idempotency)
        result = await session.execute(select(ResearchRun).where(ResearchRun.id == run_id))
        run = result.scalar_one_or_none()

        if not run:
            raise ValueError(f"Research run {run_id} not found")

        # Idempotency: Skip if already completed or running
        if run.status in ["completed", "running"]:
            logger.info(f"Run {run_id} already {run.status}, skipping")
            return {
                "run_id": run_id,
                "status": run.status,
                "message": f"Run already {run.status}",
            }

        # Initialize provider
        if settings.bytez_api_key:
            try:
                provider = BytezProvider(
                    api_key=settings.bytez_api_key,
                    config={
                        "embed_model": settings.bytez_embed_model,
                        "plan_model": settings.bytez_plan_model,
                        "classify_model": settings.bytez_classify_model,
                        "summarize_model": settings.bytez_summarize_model,
                    },
                )
            except Exception as e:
                logger.warning(f"Failed to initialize BytezProvider: {e}, using MockProvider")
                provider = MockProvider()
        else:
            provider = MockProvider()

        # Execute pipeline with progress callback
        def update_progress(stage: PipelineStage, progress: float):
            """Update Celery task state"""
            task.update_state(
                state="PROGRESS",
                meta={
                    "run_id": run_id,
                    "stage": stage.value,
                    "progress": progress,
                    "status": run.status,
                },
            )

        # Run pipeline
        context = await run_pipeline(
            run_id=run_id,
            session=session,
            provider=provider,
        )

        await provider.close()
        await engine.dispose()

        return {
            "run_id": run_id,
            "status": "completed",
            "papers_count": len(context.papers),
            "ranked_count": len(context.ranked_papers),
            "tagged_count": len(context.tagged_papers),
            "clusters_count": len(context.clusters),
            "gaps_count": len(context.gaps),
            "duration": context.get_duration(),
        }


async def _mark_run_failed(run_id: int, error_message: str):
    """Mark run as failed"""

    engine = create_async_engine(
        settings.database_url.replace("postgresql://", "postgresql+asyncpg://"),
        echo=False,
    )

    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with async_session() as session:
        await session.execute(
            update(ResearchRun)
            .where(ResearchRun.id == run_id)
            .values(
                status="failed",
                updated_at=datetime.utcnow(),
            )
        )
        await session.commit()

    await engine.dispose()
