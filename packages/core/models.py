"""SQLAlchemy models for Aut Scholar database schema"""

from sqlalchemy import (
    JSON,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

Base = declarative_base()


class ResearchRun(Base):
    """Research run tracking table"""

    __tablename__ = "research_runs"

    id = Column(Integer, primary_key=True, index=True)
    goal = Column(Text, nullable=False, comment="Research question or goal")
    status = Column(
        String(50),
        default="pending",
        index=True,
        comment="Status: pending, running, completed, failed",
    )
    progress = Column(Float, default=0.0, comment="Progress percentage 0-100")
    config = Column(JSON, nullable=True, comment="Run configuration as JSON")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    # Relationships
    run_papers = relationship("RunPaper", back_populates="run", cascade="all, delete-orphan")
    reports = relationship("RunReport", back_populates="run", cascade="all, delete-orphan")
    metrics = relationship("RunMetric", back_populates="run", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<ResearchRun(id={self.id}, goal='{self.goal[:50]}...', status='{self.status}')>"


class Paper(Base):
    """Academic paper metadata table"""

    __tablename__ = "papers"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(Text, nullable=False, index=True)
    abstract = Column(Text, nullable=True)
    url = Column(String(1000), nullable=True)
    year = Column(Integer, nullable=True, index=True)
    venue = Column(String(500), nullable=True, comment="Conference or journal name")
    doi = Column(String(255), nullable=True, unique=True, index=True)
    source = Column(
        String(100),
        nullable=True,
        index=True,
        comment="Source API: semantic_scholar, bytez, etc.",
    )
    citations = Column(Integer, default=0, index=True, comment="Number of citations")
    raw_json = Column(JSON, nullable=True, comment="Raw API response")
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    run_papers = relationship("RunPaper", back_populates="paper", cascade="all, delete-orphan")
    chunks = relationship("PaperChunk", back_populates="paper", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Paper(id={self.id}, title='{self.title[:50]}...', year={self.year})>"


class RunPaper(Base):
    """Junction table linking research runs to papers with scores"""

    __tablename__ = "run_papers"

    id = Column(Integer, primary_key=True, index=True)
    run_id = Column(Integer, ForeignKey("research_runs.id", ondelete="CASCADE"), nullable=False)
    paper_id = Column(Integer, ForeignKey("papers.id", ondelete="CASCADE"), nullable=False)

    # Scoring metrics
    relevance_score = Column(Float, nullable=True, comment="Relevance score 0-1")
    recency_score = Column(Float, nullable=True, comment="Recency score 0-1")
    citation_score = Column(Float, nullable=True, comment="Citation score 0-1")
    final_score = Column(Float, nullable=True, index=True, comment="Combined final score")

    tags = Column(JSON, nullable=True, comment="Additional tags or metadata")
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    run = relationship("ResearchRun", back_populates="run_papers")
    paper = relationship("Paper", back_populates="run_papers")

    # Ensure unique run-paper combinations
    __table_args__ = (
        Index("idx_run_paper_unique", "run_id", "paper_id", unique=True),
        Index("idx_run_paper_score", "run_id", "final_score"),
    )

    def __repr__(self):
        return (
            f"<RunPaper(run_id={self.run_id}, paper_id={self.paper_id}, score={self.final_score})>"
        )


class PaperChunk(Base):
    """Paper text chunks for embeddings and retrieval"""

    __tablename__ = "paper_chunks"

    id = Column(Integer, primary_key=True, index=True)
    paper_id = Column(Integer, ForeignKey("papers.id", ondelete="CASCADE"), nullable=False)
    chunk_text = Column(Text, nullable=False)
    chunk_index = Column(Integer, nullable=False, comment="Order of chunk in paper")

    # Optional pgvector embedding - will be added dynamically if extension exists
    # embedding = Column(Vector(dim=768), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    paper = relationship("Paper", back_populates="chunks")

    __table_args__ = (Index("idx_paper_chunk_order", "paper_id", "chunk_index"),)

    def __repr__(self):
        return (
            f"<PaperChunk(id={self.id}, paper_id={self.paper_id}, chunk_index={self.chunk_index})>"
        )


class RunReport(Base):
    """Generated reports for research runs"""

    __tablename__ = "run_reports"

    id = Column(Integer, primary_key=True, index=True)
    run_id = Column(
        Integer,
        ForeignKey("research_runs.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    report_markdown = Column(Text, nullable=True, comment="Report in markdown format")
    report_json = Column(JSON, nullable=True, comment="Structured report data")
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    # Relationships
    run = relationship("ResearchRun", back_populates="reports")

    def __repr__(self):
        return f"<RunReport(id={self.id}, run_id={self.run_id})>"


class RunMetric(Base):
    """Metrics and telemetry for research runs"""

    __tablename__ = "run_metrics"

    id = Column(Integer, primary_key=True, index=True)
    run_id = Column(Integer, ForeignKey("research_runs.id", ondelete="CASCADE"), nullable=False)
    stage = Column(
        String(100),
        nullable=False,
        index=True,
        comment="Pipeline stage: fetch, embed, score, etc.",
    )
    name = Column(String(200), nullable=False, index=True, comment="Metric name")
    value = Column(Float, nullable=False, comment="Metric value")
    unit = Column(String(50), nullable=True, comment="Unit of measurement")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)

    # Relationships
    run = relationship("ResearchRun", back_populates="metrics")

    __table_args__ = (
        Index("idx_run_metric_stage", "run_id", "stage"),
        Index("idx_metric_name_time", "name", "created_at"),
    )

    def __repr__(self):
        return f"<RunMetric(run_id={self.run_id}, stage='{self.stage}', name='{self.name}', value={self.value})>"  # noqa: E501

    # noqa: E501


# Helper function to check and enable pgvector
def enable_pgvector_if_available():
    """
    Dynamically add pgvector column to PaperChunk if extension is available.
    This should be called before creating tables.
    """
    try:
        from pgvector.sqlalchemy import Vector

        # Add embedding column dynamically
        if not hasattr(PaperChunk, "embedding"):
            PaperChunk.embedding = Column(
                Vector(768), nullable=True, comment="Text embedding vector (768 dimensions)"
            )
            print("✅ pgvector support enabled for PaperChunk.embedding")
            return True
    except ImportError:
        print("ℹ️  pgvector not available, skipping embedding column")
        return False
    return False
