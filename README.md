# Aut Scholar

**Self-Initiated Research Agent for Automated Academic Discovery**

A production-ready FastAPI + Celery + Streamlit system for autonomous academic literature research using Bytez Model API for AI operations.

## Overview

Aut-Scholar automates academic research by discovering papers from multiple sources, ranking them by relevance, and generating comprehensive research reports.

### Full Pipeline Stages

```
plan → retrieve → clean → embed → classify → rank/cluster → summarize/report
```

1. **Plan**: Generate research strategy using BART-CNN (Bytez Model API)
2. **Retrieve**: Fetch papers from arXiv and Semantic Scholar with rate limiting
3. **Clean**: Deduplicate and normalize paper metadata
4. **Embed**: Generate 768-dimensional embeddings using nomic-embed (Bytez)
5. **Classify**: Zero-shot classification with BART-MNLI (Bytez)
6. **Rank/Cluster**: Score papers by relevance, recency, and citations
7. **Summarize/Report**: Generate markdown research reports (Bytez)

## Key Features

- **Multi-Source Retrieval**: arXiv + Semantic Scholar with connector-level rate limiting
- **Bytez Model API Integration**: Free-tier-safe models for all AI operations
- **Real-time Progress Tracking**: Streamlit UI with live status updates
- **Database Persistence**: PostgreSQL + Alembic migrations
- **Async Task Processing**: Celery + Redis for background job execution
- **Complete Evidence Trail**: DB metrics for every pipeline stage

## Tech Stack

- **API**: FastAPI with async/await
- **Worker**: Celery with asyncio support
- **UI**: Streamlit for interactive dashboards
- **Database**: PostgreSQL 15 with SQLAlchemy Alembic
- **Cache**: Redis 7
- **AI Models**: Bytez Model API (free tier)
- **Connectors**: httpx async clients with retry logic

##Configuration

### Bytez Model API (Free-Tier Safe)

```bash
BYTEZ_API_KEY=your_key_here

# Models (all free-tier compatible)
BYTEZ_PLAN_MODEL=facebook/bart-large-cnn
BYTEZ_CLASSIFY_MODEL=facebook/bart-large-mnli  
BYTEZ_SUMMARIZE_MODEL=facebook/bart-large-cnn
BYTEZ_EMBED_MODEL=nomic-ai/nomic-embed-text-v1.5
```

### Rate Limiting

```bash
# Connector throttling (respects API limits)
ARXIV_MIN_INTERVAL_SECONDS=3.0        # arXiv: max 1 req per 3s
SEMSCHOLAR_MIN_INTERVAL_SECONDS=1.0   # Semantic Scholar: max 1 req per 1s
```

## Quick Start

### Local Development

```bash
# 1. Clone and configure
cp .env.example .env
# Edit .env with your BYTEZ_API_KEY

# 2. Start all services
docker compose up --build -d

# 3. Wait for services to be healthy (~30s)
docker compose ps

# 4. Access applications
# Streamlit UI: http://localhost:8501
# API Swagger: http://localhost:8000/docs
# API Health: http://localhost:8000/health
```

### Verification

```bash
# Run end-to-end smoke test
./scripts/ui_smoke.sh

# Evidence saved to: evidence/ui_run_smoke/
# - run_status.json
# - papers.json  
# - report.json
# - headers + DB metrics
```

## Metrics & Validation

### Pipeline Performance (Example from Run #3)

| Stage | Duration | Items In | Items Out | Notes |
|-------|----------|----------|-----------|-------|
| **plan** | 18.8s | - | - | BART-CNN |
| **classify** | 29.7s | 20 | 19 | BART-MNLI |
| **embed** | 35.7s | 19 | 19 | 768-dim vectors |
| **summarize** | 1.7s | - | - | Report generation |

### Paper Discovery

- **Total Retrieved**: 20 papers (arXiv + Semantic Scholar)
- **After Deduplication**: 19 unique papers
- **Final Ranked Output**: 19 papers with relevance scores
- **Report Generated**: 1,540 characters markdown

### Bytez Model API

- **Endpoint**: `POST https://api.bytez.com/models/v2/{modelId}`
- **Auth**: Raw API key (no "Bearer" prefix)
- **All Operations**: 200 OK on free tier
- **Total AI Time**: ~86s per run (plan + classify + embed + summarize)

## Resume-Ready Metrics

Use these concise bullet points for your resume or portfolio:

- Built autonomous research pipeline processing 20+ papers/run with 4-stage AI workflow (plan → classify → embed → summarize) using Bytez Model API
- Implemented rate-limited multi-source connectors (arXiv + Semantic Scholar) with 429 retry handling and per-request throttling (3s/1s intervals)
- Designed FastAPI + Celery + PostgreSQL system with real-time Streamlit UI, achieving <90s total AI processing time using free-tier BART models

## Architecture

```
┌─────────────┐
│  Streamlit  │  ← User Interface (port 8501)
│     UI      │
└──────┬──────┘
       │
   ┌───▼────┐
   │FastAPI │  ← REST API (port 8000)
   │  API   │
   └───┬────┘
       │
   ┌───▼────┐      ┌──────────┐
   │ Celery │──────│  Redis   │  ← Task Queue
   │ Worker │      └──────────┘
   └───┬────┘
       │
   ┌───▼────────┐  ┌───────────┐
   │ PostgreSQL │  │  Bytez    │  ← External Services
   │  Database  │  │ Model API │
   └────────────┘  └───────────┘
```

## Project Structure

```
aut-scholar/
├── apps/
│   ├── api/          # FastAPI application
│   ├── worker/       # Celery worker
│   └── ui/           # Streamlit dashboard
├── packages/core/
│   ├── connectors/   # arXiv, Semantic Scholar clients
│   ├── pipeline/     # Research pipeline stages
│   ├── providers/    # Bytez AI provider
│   └── models.py     # SQLAlchemy models
├── scripts/
│   ├── ui_smoke.sh   # End-to-end verification
│   └── bytez_smoke.py # AI provider testing
├── docs/
│   ├── API.md
│   ├── CONNECTORS.md
│   └── PROVIDERS.md
└── evidence/         # Test run outputs (gitignored)
```

## Development

### Database Migrations

```bash
# Create migration
docker compose exec api alembic revision --autogenerate -m "description"

# Apply migrations
docker compose exec api alembic upgrade head
```

### Testing

```bash
# Run tests
make test

# Or directly
docker compose exec api pytest
```

### Logs

```bash
# API logs
docker compose logs -f api

# Worker logs
docker compose logs -f worker

# All services
docker compose logs -f
```

## Troubleshooting

### Bytez API Errors

- **403 Forbidden**: Model not available on free tier → check model IDs in config
- **401 Unauthorized**: Invalid API key → verify `BYTEZ_API_KEY` in `.env`
- **Timeouts**: Large batches → reduce `max_papers` parameter

### Rate Limiting

- **429 Too Many Requests**: Connectors automatically retry with exponential backoff
- Adjust intervals via `ARXIV_MIN_INTERVAL_SECONDS` and `SEMSCHOLAR_MIN_INTERVAL_SECONDS`

### Database Issues

```bash
# Reset database (WARNING: deletes all data)
docker compose down -v
docker compose up -d
```

## Production Deployment

1. Use stronger passwords in production `.env`
2. Enable HTTPS for API endpoint
3. Configure Redis persistence
4. Set up database backups
5. Monitor Bytez API quotas

## License

MIT

## Contributing

Contributions welcome! Please:
1. Fork the repository
2. Create a feature branch
3. Add tests for new functionality
4. Submit a pull request

---

**Built with**: FastAPI • Celery • Streamlit • PostgreSQL • Redis • Bytez Model API
