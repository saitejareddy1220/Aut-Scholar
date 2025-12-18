# API Usage Guide

## Overview

The Aut Scholar API provides endpoints for automated academic research discovery and analysis.

Base URL: `http://localhost:8000`

## Authentication

Currently, no authentication is required. API access control will be added in future versions.

## Endpoints

### 1. Create Research Run

**POST** `/runs`

Create a new research run and enqueue for background processing.

**Request Body**:
```json
{
  "goal": "Survey recent advances in quantum computing for cryptography",
  "max_papers": 30,
  "sources": ["arxiv", "semantic_scholar"],
  "focus_areas": ["QKD", "lattice cryptography", "post-quantum"],
  "date_range": {"start": 2020, "end": 2024}
}
```

**Response** (201 Created):
```json
{
  "run_id": 42,
  "status": "pending",
  "message": "Research run created and queued for processing",
  "celery_task_id": "abc-123-def-456"
}
```

**curl Example**:
```bash
curl -X POST http://localhost:8000/runs \
  -H "Content-Type: application/json" \
  -d '{
    "goal": "Survey recent advances in quantum computing for cryptography",
    "max_papers": 30,
    "sources": ["arxiv", "semantic_scholar"],
    "focus_areas": ["QKD", "lattice cryptography"]
  }'
```

---

### 2. Get Run Status

**GET** `/runs/{run_id}`

Get real-time status, progress, and key metrics for a research run.

**Response**:
```json
{
  "run_id": 42,
  "goal": "Survey recent advances in quantum computing for cryptography",
  "status": "running",
  "progress": 65.0,
  "created_at": "2024-01-15T10:30:00Z",
  "updated_at": "2024-01-15T10:32:15Z",
  "config": {
    "max_papers": 30,
    "sources": ["arxiv", "semantic_scholar"]
  },
  "celery_task_id": "abc-123-def-456",
  "celery_state": "PROGRESS",
  "metrics": {
    "papers_discovered": 45,
    "papers_ranked": 45,
    "papers_tagged": 20,
    "clusters_created": 5,
    "gaps_identified": 3,
    "total_duration": 125.5
  }
}
```

**Status Values**:
- `pending` - Queued, not yet started
- `running` - Pipeline executing
- `completed` - Successfully finished
- `failed` - Error occurred

**curl Example**:
```bash
curl http://localhost:8000/runs/42
```

---

### 3. Get Ranked Papers

**GET** `/runs/{run_id}/papers?page=1&page_size=20`

Get ranked papers for a research run with pagination.

**Query Parameters**:
- `page` (default: 1) - Page number
- `page_size` (default: 20, max: 100) - Items per page

**Response**:
```json
{
  "run_id": 42,
  "papers": [
    {
      "paper_id": "2301.12345",
      "title": "Quantum Key Distribution Using Lattice-Based Cryptography",
      "abstract": "We present a novel approach...",
      "authors": [
        {"name": "Alice Smith"},
        {"name": "Bob Johnson"}
      ],
      "year": 2023,
      "venue": "CRYPTO",
      "url": "https://arxiv.org/abs/2301.12345",
      "citations": 45,
      "relevance_score": 0.92,
      "recency_score": 0.85,
      "citation_score": 0.67,
      "final_score": 0.87,
      "tags": ["cryptography", "quantum"]
    }
  ],
  "total": 45,
  "page": 1,
  "page_size": 20,
  "total_pages": 3
}
```

**curl Examples**:
```bash
# Get first page (default)
curl http://localhost:8000/runs/42/papers

# Get specific page with custom size
curl "http://localhost:8000/runs/42/papers?page=2&page_size=50"
```

---

### 4. Get Research Report

**GET** `/runs/{run_id}/report`

Get the generated research report in both markdown and JSON formats.

**Response**:
```json
{
  "run_id": 42,
  "markdown": "# Research Report\n\n## Executive Summary\n\nThis report summarizes...",
  "json_data": {
    "total_papers": 45,
    "date_range": "2020-2024",
    "top_papers": [
      {
        "title": "Quantum Key Distribution...",
        "score": 0.87
      }
    ],
    "key_findings": [
      "Lattice-based methods dominate recent research",
      "Significant progress in practical implementations"
    ],
    "research_gaps": [
      "Limited work on hardware acceleration",
      "Few comparisons with classical methods"
    ]
  },
  "created_at": "2024-01-15T10:35:00Z",
  "updated_at": "2024-01-15T10:35:00Z"
}
```

**curl Example**:
```bash
curl http://localhost:8000/runs/42/report

# Save markdown to file
curl http://localhost:8000/runs/42/report | jq -r '.markdown' > report.md
```

---

### 5. Answer Inquiry Question

**POST** `/runs/{run_id}/inquiry/answer`

Submit an answer to an inquiry question and trigger refinement.

**Request Body**:
```json
{
  "question_id": "clarify_scope_1",
  "answer": "Focus specifically on post-quantum cryptography, especially lattice-based and code-based schemes. Exclude quantum annealing approaches."
}
```

**Response**:
```json
{
  "run_id": 42,
  "message": "Answer recorded. Refinement process started.",
  "refine_task_id": "xyz-789-abc-012"
}
```

**curl Example**:
```bash
curl -X POST http://localhost:8000/runs/42/inquiry/answer \
  -H "Content-Type: application/json" \
  -d '{
    "question_id": "clarify_scope_1",
    "answer": "Focus on post-quantum cryptography, specifically lattice-based schemes"
  }'
```

---

## Error Responses

All errors return a consistent format:

```json
{
  "error": "Not Found",
  "detail": "Run 123 not found",
  "status_code": 404
}
```

**Common Status Codes**:
- `400` - Bad Request (invalid parameters)
- `404` - Not Found (resource doesn't exist)
- `422` - Validation Error (invalid request body)
- `425` - Too Early (resource not ready yet)
- `500` - Internal Server Error

---

## Complete Workflow Example

```bash
# 1. Create a research run
RUN_ID=$(curl -s -X POST http://localhost:8000/runs \
  -H "Content-Type: application/json" \
  -d '{
    "goal": "Machine learning for autonomous vehicles",
    "max_papers": 20,
    "sources": ["arxiv", "semantic_scholar"],
    "focus_areas": ["perception", "planning"]
  }' | jq -r '.run_id')

echo "Created run: $RUN_ID"

# 2. Poll for completion
while true; do
  STATUS=$(curl -s http://localhost:8000/runs/$RUN_ID | jq -r '.status')
  PROGRESS=$(curl -s http://localhost:8000/runs/$RUN_ID | jq -r '.progress')
  
  echo "Status: $STATUS, Progress: $PROGRESS%"
  
  if [ "$STATUS" = "completed" ] || [ "$STATUS" = "failed" ]; then
    break
  fi
  
  sleep 5
done

# 3. Get papers
curl -s "http://localhost:8000/runs/$RUN_ID/papers?page=1&page_size=10" | jq '.papers[] | {title, final_score}'

# 4. Get report
curl -s http://localhost:8000/runs/$RUN_ID/report | jq -r '.markdown' > report_$RUN_ID.md

echo "Report saved to report_$RUN_ID.md"
```

---

## Interactive API Documentation

Visit the interactive API documentation:
- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

These interfaces allow you to:
- Explore all endpoints
- See request/response schemas
- Try out API calls directly from the browser
- View example requests and responses

---

## Rate Limiting

Currently no rate limiting is enforced. Future versions will implement:
- Per-IP rate limits
- Per-user quotas (when authentication is added)

---

## Versioning

The API is currently at version `1.0.0`. Future breaking changes will be released under new versions (e.g., `/v2/runs`).
