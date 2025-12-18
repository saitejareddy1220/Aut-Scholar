"""Initial schema

Revision ID: 7e0e8f806798
Revises: 
Create Date: 2025-12-16 01:40:27.089542

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSON


# revision identifiers, used by Alembic.
revision: str = '7e0e8f806798'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema - create all tables."""
    # Note: pgvector extension not included as it requires additional setup
    # If needed, install manually: CREATE EXTENSION IF NOT EXISTS vector;
    
    # Create research_runs table
    op.create_table(
        'research_runs',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('goal', sa.Text(), nullable=False, comment='Research question or goal'),
        sa.Column('status', sa.String(length=50), nullable=True, comment='Status: pending, running, completed, failed'),
        sa.Column('progress', sa.Float(), nullable=True, comment='Progress percentage 0-100'),
        sa.Column('config', JSON, nullable=True, comment='Run configuration as JSON'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_research_runs_id'), 'research_runs', ['id'], unique=False)
    op.create_index(op.f('ix_research_runs_status'), 'research_runs', ['status'], unique=False)
    op.create_index(op.f('ix_research_runs_created_at'), 'research_runs', ['created_at'], unique=False)

    # Create papers table
    op.create_table(
        'papers',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('title', sa.Text(), nullable=False),
        sa.Column('abstract', sa.Text(), nullable=True),
        sa.Column('url', sa.String(length=1000), nullable=True),
        sa.Column('year', sa.Integer(), nullable=True),
        sa.Column('venue', sa.String(length=500), nullable=True, comment='Conference or journal name'),
        sa.Column('doi', sa.String(length=255), nullable=True),
        sa.Column('source', sa.String(length=100), nullable=True, comment='Source API: semantic_scholar, bytez, etc.'),
        sa.Column('citations', sa.Integer(), nullable=True, comment='Number of citations'),
        sa.Column('raw_json', JSON, nullable=True, comment='Raw API response'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_papers_id'), 'papers', ['id'], unique=False)
    op.create_index(op.f('ix_papers_title'), 'papers', ['title'], unique=False)
    op.create_index(op.f('ix_papers_year'), 'papers', ['year'], unique=False)
    op.create_index(op.f('ix_papers_doi'), 'papers', ['doi'], unique=True)
    op.create_index(op.f('ix_papers_source'), 'papers', ['source'], unique=False)
    op.create_index(op.f('ix_papers_citations'), 'papers', ['citations'], unique=False)

    # Create run_papers junction table
    op.create_table(
        'run_papers',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('run_id', sa.Integer(), nullable=False),
        sa.Column('paper_id', sa.Integer(), nullable=False),
        sa.Column('relevance_score', sa.Float(), nullable=True, comment='Relevance score 0-1'),
        sa.Column('recency_score', sa.Float(), nullable=True, comment='Recency score 0-1'),
        sa.Column('citation_score', sa.Float(), nullable=True, comment='Citation score 0-1'),
        sa.Column('final_score', sa.Float(), nullable=True, comment='Combined final score'),
        sa.Column('tags', JSON, nullable=True, comment='Additional tags or metadata'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.ForeignKeyConstraint(['paper_id'], ['papers.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['run_id'], ['research_runs.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_run_papers_id'), 'run_papers', ['id'], unique=False)
    op.create_index('idx_run_paper_unique', 'run_papers', ['run_id', 'paper_id'], unique=True)
    op.create_index('idx_run_paper_score', 'run_papers', ['run_id', 'final_score'], unique=False)

    # Create paper_chunks table
    op.create_table(
        'paper_chunks',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('paper_id', sa.Integer(), nullable=False),
        sa.Column('chunk_text', sa.Text(), nullable=False),
        sa.Column('chunk_index', sa.Integer(), nullable=False, comment='Order of chunk in paper'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.ForeignKeyConstraint(['paper_id'], ['papers.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_paper_chunks_id'), 'paper_chunks', ['id'], unique=False)
    op.create_index('idx_paper_chunk_order', 'paper_chunks', ['paper_id', 'chunk_index'], unique=False)
    
    # Add pgvector embedding column if extension exists
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM pg_extension WHERE extname = 'vector'
            ) THEN
                ALTER TABLE paper_chunks ADD COLUMN embedding vector(768);
                CREATE INDEX idx_paper_chunks_embedding ON paper_chunks USING ivfflat (embedding vector_cosine_ops);
            END IF;
        END
        $$;
    """)

    # Create run_reports table
    op.create_table(
        'run_reports',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('run_id', sa.Integer(), nullable=False),
        sa.Column('report_markdown', sa.Text(), nullable=True, comment='Report in markdown format'),
        sa.Column('report_json', JSON, nullable=True, comment='Structured report data'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.ForeignKeyConstraint(['run_id'], ['research_runs.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_run_reports_id'), 'run_reports', ['id'], unique=False)
    op.create_index(op.f('ix_run_reports_run_id'), 'run_reports', ['run_id'], unique=True)

    # Create run_metrics table
    op.create_table(
        'run_metrics',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('run_id', sa.Integer(), nullable=False),
        sa.Column('stage', sa.String(length=100), nullable=False, comment='Pipeline stage: fetch, embed, score, etc.'),
        sa.Column('name', sa.String(length=200), nullable=False, comment='Metric name'),
        sa.Column('value', sa.Float(), nullable=False, comment='Metric value'),
        sa.Column('unit', sa.String(length=50), nullable=True, comment='Unit of measurement'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.ForeignKeyConstraint(['run_id'], ['research_runs.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_run_metrics_id'), 'run_metrics', ['id'], unique=False)
    op.create_index(op.f('ix_run_metrics_stage'), 'run_metrics', ['stage'], unique=False)
    op.create_index(op.f('ix_run_metrics_name'), 'run_metrics', ['name'], unique=False)
    op.create_index(op.f('ix_run_metrics_created_at'), 'run_metrics', ['created_at'], unique=False)
    op.create_index('idx_run_metric_stage', 'run_metrics', ['run_id', 'stage'], unique=False)
    op.create_index('idx_metric_name_time', 'run_metrics', ['name', 'created_at'], unique=False)


def downgrade() -> None:
    """Downgrade schema - drop all tables."""
    
    # Drop all tables in reverse order (due to foreign keys)
    op.drop_index('idx_metric_name_time', table_name='run_metrics')
    op.drop_index('idx_run_metric_stage', table_name='run_metrics')
    op.drop_index(op.f('ix_run_metrics_created_at'), table_name='run_metrics')
    op.drop_index(op.f('ix_run_metrics_name'), table_name='run_metrics')
    op.drop_index(op.f('ix_run_metrics_stage'), table_name='run_metrics')
    op.drop_index(op.f('ix_run_metrics_id'), table_name='run_metrics')
    op.drop_table('run_metrics')
    
    op.drop_index(op.f('ix_run_reports_run_id'), table_name='run_reports')
    op.drop_index(op.f('ix_run_reports_id'), table_name='run_reports')
    op.drop_table('run_reports')
    
    # Drop embedding index if exists
    op.execute("DROP INDEX IF EXISTS idx_paper_chunks_embedding")
    op.drop_index('idx_paper_chunk_order', table_name='paper_chunks')
    op.drop_index(op.f('ix_paper_chunks_id'), table_name='paper_chunks')
    op.drop_table('paper_chunks')
    
    op.drop_index('idx_run_paper_score', table_name='run_papers')
    op.drop_index('idx_run_paper_unique', table_name='run_papers')
    op.drop_index(op.f('ix_run_papers_id'), table_name='run_papers')
    op.drop_table('run_papers')
    
    op.drop_index(op.f('ix_papers_citations'), table_name='papers')
    op.drop_index(op.f('ix_papers_source'), table_name='papers')
    op.drop_index(op.f('ix_papers_doi'), table_name='papers')
    op.drop_index(op.f('ix_papers_year'), table_name='papers')
    op.drop_index(op.f('ix_papers_title'), table_name='papers')
    op.drop_index(op.f('ix_papers_id'), table_name='papers')
    op.drop_table('papers')
    
    op.drop_index(op.f('ix_research_runs_created_at'), table_name='research_runs')
    op.drop_index(op.f('ix_research_runs_status'), table_name='research_runs')
    op.drop_index(op.f('ix_research_runs_id'), table_name='research_runs')
    op.drop_table('research_runs')
