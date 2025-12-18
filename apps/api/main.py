"""Complete FastAPI application with all routes"""

import math
from contextlib import asynccontextmanager
from datetime import datetime

import redis.asyncio as redis
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from apps.api.schemas import (
    CreateRunRequest,
    CreateRunResponse,
    ErrorResponse,
    InquiryAnswerRequest,
    InquiryAnswerResponse,
    PaginatedPapersResponse,
    PaperAuthor,
    PaperResponse,
    ReportResponse,
    RunMetricSummary,
    RunStatusResponse,
)
from packages.core.config import settings
from packages.core.database import check_db_health, init_db
from packages.core.models import Paper, ResearchRun, RunMetric, RunPaper, RunReport
from packages.core.tasks import process_run


# Application state
class AppState:
    redis_client: redis.Redis = None
    db_engine = None
    db_session_factory = None


app_state = AppState()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize resources on startup and cleanup on shutdown"""
    # Startup
    print("🚀 Starting API service...")

    # Initialize database
    db_url = settings.database_url.replace("postgresql://", "postgresql+asyncpg://")
    app_state.db_engine = create_async_engine(
        db_url,
        echo=settings.log_level == "DEBUG",
        pool_pre_ping=True,
        pool_size=10,
        max_overflow=20,
    )

    app_state.db_session_factory = sessionmaker(
        app_state.db_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    await init_db(app_state.db_engine)
    print("✅ Database initialized")

    # Initialize Redis
    app_state.redis_client = redis.from_url(
        settings.redis_url,
        decode_responses=True,
    )
    await app_state.redis_client.ping()
    print("✅ Redis connected")

    # Warm up Bytez embeddings (non-blocking, non-fatal)
    from packages.core.providers.warmup import warmup_bytez_embeddings
    import asyncio
    
    asyncio.create_task(warmup_bytez_embeddings())

    yield

    # Shutdown
    print("🛑 Shutting down API service...")
    if app_state.redis_client:
        await app_state.redis_client.close()
    if app_state.db_engine:
        await app_state.db_engine.dispose()
    print("✅ API service stopped")


app = FastAPI(
    title="Aut Scholar API",
    description="Self-Initiated Research Agent for automated academic research discovery and analysis",  # noqa: E501
    version="1.0.0",
    lifespan=lifespan,
    responses={
        404: {"model": ErrorResponse, "description": "Resource not found"},
        422: {"model": ErrorResponse, "description": "Validation error"},
        500: {"model": ErrorResponse, "description": "Internal server error"},
    },
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# =============== Error Handlers ===============


@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    return JSONResponse(
        status_code=exc.status_code,
        content=ErrorResponse(
            error=exc.detail,
            detail=str(exc.detail) if exc.detail else None,
            status_code=exc.status_code,
        ).model_dump(),
    )


@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    return JSONResponse(
        status_code=500,
        content=ErrorResponse(
            error="Internal Server Error",
            detail=str(exc),
            status_code=500,
        ).model_dump(),
    )


# =============== Health Endpoint ===============


@app.get("/health")
async def health():
    """Health check endpoint"""
    services = {
        "api": "healthy",
        "database": "unknown",
        "redis": "unknown",
    }

    # Check database
    try:
        db_healthy = await check_db_health(app_state.db_engine)
        services["database"] = "healthy" if db_healthy else "unhealthy"
    except Exception as e:
        services["database"] = f"unhealthy: {str(e)}"

    # Check Redis
    try:
        await app_state.redis_client.ping()
        services["redis"] = "healthy"
    except Exception as e:
        services["redis"] = f"unhealthy: {str(e)}"

    overall_status = "healthy" if all(s == "healthy" for s in services.values()) else "degraded"

    return {
        "status": overall_status,
        "timestamp": datetime.utcnow(),
        "version": "1.0.0",
        "services": services,
    }


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "name": "Aut Scholar API",
        "version": "1.0.0",
        "description": "Self-Initiated Research Agent",
        "docs": "/docs",
        "health": "/health",
    }


# =============== Run Endpoints ===============


@app.post("/runs", response_model=CreateRunResponse, status_code=201, tags=["Runs"])
async def create_run(request: CreateRunRequest):
    """
    Create a new research run and enqueue for background processing.

    The run will be processed asynchronously by Celery workers.
    You can poll GET /runs/{id} to track progress.
    """
    async with app_state.db_session_factory() as session:
        # Create research run in database
        run = ResearchRun(
            goal=request.goal,
            status="pending",
            progress=0.0,
            config={
                "max_papers": request.max_papers,
                "sources": request.sources,
                "focus_areas": request.focus_areas,
                "search_queries": [request.goal],  # Will be refined by planner
                "date_range": request.date_range,
            },
        )
        session.add(run)
        await session.commit()
        await session.refresh(run)

        run_id = run.id

    # Enqueue Celery task
    task = process_run.delay(run_id)

    # Store task ID in Redis for tracking
    await app_state.redis_client.setex(
        f"run:{run_id}:task_id",
        86400,  # 24 hours
        task.id,
    )

    return CreateRunResponse(
        run_id=run_id,
        status="pending",
        message="Research run created and queued for processing",
        celery_task_id=task.id,
    )


@app.get("/runs/{run_id}", response_model=RunStatusResponse, tags=["Runs"])
async def get_run_status(run_id: int):
    """
    Get status, progress, and key metrics for a research run.

    Returns real-time progress updates from the pipeline execution.
    """
    async with app_state.db_session_factory() as session:
        result = await session.execute(select(ResearchRun).where(ResearchRun.id == run_id))
        run = result.scalar_one_or_none()

        if not run:
            raise HTTPException(status_code=404, detail=f"Run {run_id} not found")

        # Get Celery task ID from Redis
        task_id = await app_state.redis_client.get(f"run:{run_id}:task_id")

        # Get Celery task state
        celery_state = None
        if task_id:
            from celery.result import AsyncResult

            task_result = AsyncResult(task_id)
            celery_state = task_result.state

        # Get key metrics
        metrics_result = await session.execute(select(RunMetric).where(RunMetric.run_id == run_id))
        metrics_rows = metrics_result.scalars().all()

        # Build metrics summary
        metrics_summary = RunMetricSummary()
        for metric in metrics_rows:
            if metric.name == "unique_papers":
                metrics_summary.papers_discovered = int(metric.value)
            elif metric.name == "papers_ranked":
                metrics_summary.papers_ranked = int(metric.value)
            elif metric.name == "papers_tagged":
                metrics_summary.papers_tagged = int(metric.value)
            elif metric.name == "num_clusters":
                metrics_summary.clusters_created = int(metric.value)
            elif metric.name == "gaps_identified":
                metrics_summary.gaps_identified = int(metric.value)
        
        # UI consistency: If papers_fetched wasn't explicitly tracked, use papers_discovered
        # This prevents confusing "0 fetched but 20 ranked" in the UI
        if metrics_summary.papers_fetched == 0 and metrics_summary.papers_discovered > 0:
            metrics_summary.papers_fetched = metrics_summary.papers_discovered
            elif metric.stage == "completed" and metric.name == "total_duration":
                metrics_summary.total_duration = metric.value

        return RunStatusResponse(
            run_id=run.id,
            goal=run.goal,
            status=run.status,
            progress=run.progress,
            created_at=run.created_at,
            updated_at=run.updated_at,
            config=run.config,
            celery_task_id=task_id,
            celery_state=celery_state,
            metrics=metrics_summary,
        )


@app.get("/runs/{run_id}/papers", response_model=PaginatedPapersResponse, tags=["Runs", "Papers"])
async def get_run_papers(
    run_id: int,
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
):
    """
    Get ranked papers for a research run with pagination.

    Papers are sorted by final_score (descending).
    """
    async with app_state.db_session_factory() as session:
        # Check if run exists
        run_result = await session.execute(select(ResearchRun).where(ResearchRun.id == run_id))
        run = run_result.scalar_one_or_none()

        if not run:
            raise HTTPException(status_code=404, detail=f"Run {run_id} not found")

        # Get total count
        count_result = await session.execute(
            select(func.count()).select_from(RunPaper).where(RunPaper.run_id == run_id)
        )
        total = count_result.scalar()

        # Calculate pagination
        offset = (page - 1) * page_size
        total_pages = math.ceil(total / page_size) if total > 0 else 0

        # Get papers with scores
        papers_result = await session.execute(
            select(RunPaper, Paper)
            .join(Paper, RunPaper.paper_id == Paper.id)
            .where(RunPaper.run_id == run_id)
            .order_by(RunPaper.final_score.desc().nullslast())
            .offset(offset)
            .limit(page_size)
        )
        papers_data = papers_result.all()

        # Build response
        papers = []
        for run_paper, paper in papers_data:
            papers.append(
                PaperResponse(
                    paper_id=str(paper.id),
                    title=paper.title,
                    abstract=paper.abstract,
                    authors=(
                        [PaperAuthor.from_any(a) for a in paper.raw_json.get("authors", [])[:5]]
                        if paper.raw_json
                        else []
                    ),
                    year=paper.year,
                    venue=paper.venue,
                    url=paper.url,
                    citations=paper.citations or 0,
                    relevance_score=run_paper.relevance_score,
                    recency_score=run_paper.recency_score,
                    citation_score=run_paper.citation_score,
                    final_score=run_paper.final_score,
                    tags=run_paper.tags.get("labels", []) if run_paper.tags else None,
                )
            )

        return PaginatedPapersResponse(
            run_id=run_id,
            papers=papers,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )


@app.get("/runs/{run_id}/report", response_model=ReportResponse, tags=["Runs", "Reports"])
async def get_run_report(run_id: int):
    """
    Get the research report for a completed run.

    Returns both markdown and JSON formats.
    """
    async with app_state.db_session_factory() as session:
        # Check if run exists
        run_result = await session.execute(select(ResearchRun).where(ResearchRun.id == run_id))
        run = run_result.scalar_one_or_none()

        if not run:
            raise HTTPException(status_code=404, detail=f"Run {run_id} not found")

        # Get report
        report_result = await session.execute(select(RunReport).where(RunReport.run_id == run_id))
        report = report_result.scalar_one_or_none()

        if not report:
            # If report doesn't exist yet, check run status
            if run.status in ["pending", "running"]:
                raise HTTPException(
                    status_code=425,
                    detail=(f"Run is still {run.status}. " "Report not yet available."),
                )
            else:
                raise HTTPException(status_code=404, detail=f"Report not found for run {run_id}")

        return ReportResponse(
            run_id=run_id,
            markdown=report.report_markdown,
            json_data=report.report_json,
            created_at=report.created_at,
            updated_at=report.updated_at,
        )


@app.post(
    "/runs/{run_id}/inquiry/answer", response_model=InquiryAnswerResponse, tags=["Runs", "Inquiry"]
)
async def answer_inquiry(run_id: int, request: InquiryAnswerRequest):
    """
    Submit an answer to an inquiry question and trigger refinement.

    This allows the system to refine the research based on user feedback.
    """
    async with app_state.db_session_factory() as session:
        # Check if run exists
        run_result = await session.execute(select(ResearchRun).where(ResearchRun.id == run_id))
        run = run_result.scalar_one_or_none()

        if not run:
            raise HTTPException(status_code=404, detail=f"Run {run_id} not found")

        # Store inquiry answer in Redis (or could be in DB)
        inquiry_key = f"run:{run_id}:inquiry:{request.question_id}"
        await app_state.redis_client.setex(
            inquiry_key,
            86400,  # 24 hours
            request.answer,
        )

        # TODO: Trigger refinement task
        # For now, just acknowledge the answer
        # refine_task = refine_run.delay(run_id, request.question_id, request.answer)

        return InquiryAnswerResponse(
            run_id=run_id,
            message=f"Answer recorded for question '{request.question_id}'. Refinement process will be implemented.",  # noqa: E501
            refine_task_id=None,  # TODO: Return actual task ID when implemented
        )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.environment == "development",
    )
