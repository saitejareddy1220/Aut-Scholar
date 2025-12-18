# Database Migrations Guide

## Overview

This project uses **Alembic** for database schema migrations with full async support.

## Schema

The database consists of 6 main tables:

1. **research_runs** - Track research jobs and their status
2. **papers** - Store academic paper metadata  
3. **run_papers** - Junction table linking runs to papers with scores
4. **paper_chunks** - Text chunks for embeddings (with optional pgvector)
5. **run_reports** - Generated research reports
6. **run_metrics** - Pipeline metrics and telemetry

## Quick Start

### 1. Start Database
```bash
make up  # Start all services including PostgreSQL
```

### 2. Run Migrations
```bash
make migrate  # Apply all pending migrations
```

### 3. Seed Sample Data
```bash
make seed  # Populate DB with sample run and papers
```

## Migration Commands

### Apply Migrations
```bash
make migrate           # Upgrade to latest
alembic upgrade head   # Same as above
alembic upgrade +1     # Upgrade one revision
```

### Rollback Migrations
```bash
make migrate-down      # Rollback last migration
alembic downgrade -1   # Same as above
alembic downgrade base # Rollback all migrations
```

### View Migration History
```bash
make migrate-history   # Show all migrations
alembic current        # Show current revision
```

### Create New Migration
```bash
make migrate-create MSG="Add new column"
# Or manually:
alembic revision -m "description"
alembic revision --autogenerate -m "auto-detected changes"
```

## Database Administration

### Connect to Database
```bash
make db-shell  # Opens psql shell
# Or:
docker-compose exec db psql -U autscholar -d autscholar
```

### Reset Database
```bash
make reset-db  # WARNING: Deletes all data
make migrate   # Re-apply migrations
make seed      # Re-seed sample data
```

### Manual Migration
```bash
# Inside the container
docker-compose exec api alembic upgrade head
docker-compose exec api python scripts/seed_db.py
```

## pgvector Support

The `paper_chunks` table optionally supports pgvector embeddings:

- **Enabled if**: PostgreSQL has pgvector extension installed
- **Dimension**: 768 (default for many embedding models)
- **Index**: IVFFlat with cosine distance

To enable pgvector:
```sql
-- In PostgreSQL
CREATE EXTENSION vector;
```

The migration will automatically:
1. Check for pgvector availability
2. Create `embedding vector(768)` column if available
3. Create cosine similarity index

## Schema Details

### research_runs
- `goal` - Research question
- `status` - pending/running/completed/failed
- `progress` - 0-100 percentage
- `config` - JSON configuration

### papers
- `title`, `abstract`, `url`
- `year`, `venue`, `doi`
- `citations` - Citation count
- `source` - API source (semantic_scholar, bytez)
- `raw_json` - Original API response

### run_papers (Junction)
- `run_id` → research_runs.id
- `paper_id` → papers.id
- `relevance_score`, `recency_score`, `citation_score`
- `final_score` - Combined ranking score
- `tags` - JSON metadata

### paper_chunks
- `paper_id` → papers.id
- `chunk_text` - Text content
- `chunk_index` - Order in paper
- `embedding` - Optional vector(768)

### run_reports
- `run_id` → research_runs.id (unique)
- `report_markdown` - Markdown report
- `report_json` - Structured data

### run_metrics
- `run_id` → research_runs.id
- `stage` - Pipeline stage (FETCHING, SCORING, etc.)
- `name` - Metric name
- `value` - Numeric value
- `unit` - Unit of measurement

## Troubleshooting

### Connection Refused
```bash
# Ensure DB is running
docker-compose ps
make up
```

### Migration Conflicts
```bash
# Check current state
alembic current
make migrate-history

# Manual resolution
alembic downgrade <revision>
# Fix conflicts in migration files
alembic upgrade head
```

### Seed Script Fails
```bash
# Ensure migrations are applied first
make migrate
# Check DB connection
make health
```

## Development Workflow

1. **Modify models** in `packages/core/models.py`
2. **Create migration**: `make migrate-create MSG="description"`
3. **Review migration** in `alembic/versions/`
4. **Test upgrade**: `make migrate`
5. **Test downgrade**: `make migrate-down`
6. **Verify schema**: `make db-shell` → `\dt` to list tables

## Production Deployment

```bash
# 1. Backup database first!
pg_dump -U autscholar autscholar > backup.sql

# 2. Run migrations
ENVIRONMENT=production make migrate

# 3. Verify
make health
```

---

For more details, see [Alembic Documentation](https://alembic.sqlalchemy.org/)
