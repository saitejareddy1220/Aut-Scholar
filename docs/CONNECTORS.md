# API Connectors Documentation

## Overview

Aut Scholar provides robust API connectors for searching academic papers from multiple sources:

- **arXiv**: Open access preprint server
- **Semantic Scholar**: AI-powered research paper search

All connectors feature:
- ✅ Rate limiting
- ✅ Automatic retries with exponential backoff  
- ✅ Request timeouts
- ✅ Redis caching
- ✅ Normalized paper objects

## Quick Start

### Using Connectors Programmatically

```python
import asyncio
from packages.core.connectors import ArxivConnector, SemanticScholarConnector

async def search_papers():
    # arXiv - no API key required
    async with ArxivConnector() as arxiv:
        papers = await arxiv.search(
            query="quantum computing",
            max_results=10,
        )
        for paper in papers:
            print(f"{paper.title} ({paper.year})")
    
    # Semantic Scholar - optional API key
    async with SemanticScholarConnector(api_key="your_key") as s2:
        papers = await s2.search(
            query="machine learning",
            max_results=10,
        )
        for paper in papers:
            print(f"{paper.title} - {paper.citations} citations")

asyncio.run(search_papers())
```

### Using CLI Tool

```bash
# Search all sources
python -m packages.core.cli.search --query "self driving urban" --limit 10

# Search specific source
python -m packages.core.cli.search --query "quantum crypto" --source arxiv

# JSON output
python -m packages.core.cli.search --query "neural networks" --format json

# Table output (default)
python -m packages.core.cli.search --query "deep learning" --format table
```

## arXiv Connector

### Features
- **No API key required**
- **Rate limit**: 180 requests/minute (safe limit)
- **Date range filtering**: Search papers within specific dates
- **Comprehensive metadata**: Title, abstract, authors, dates, categories

### Usage

```python
from datetime import datetime
from packages.core.connectors import ArxivConnector

async with ArxivConnector() as arxiv:
    # Basic search
    papers = await arxiv.search("quantum cryptography", max_results=5)
    
    # With date range
    papers = await arxiv.search(
        query="machine learning",
        max_results=20,
        start_date=datetime(2023, 1, 1),
        end_date=datetime(2023, 12, 31),
        sort_by="submittedDate",  # or "relevance", "lastUpdatedDate"
    )
```

### Response Fields
- `paper_id`: arXiv ID (e.g., "2301.12345")
- `source`: "arxiv"
- `title`, `abstract`
- `authors`: List of Author objects
- `year`, `published_date`, `updated_date`
- `venue`: arXiv category (e.g., "arXiv (cs.AI)")
- `url`: Abstract page URL
- `doi`: DOI if available
- `citations`: Always 0 (arXiv doesn't track citations)

## Semantic Scholar Connector

### Features
- **Optional API key** (gracefully degrades without)
- **Rate limits**:
  - With API key: 20 requests/minute (100/5min)
  - Without key: 2 requests/minute (10/5min)
- **Citation data**: Number of citations per paper
- **Venue information**: Conference/journal names
- **Paper details**: Fetch comprehensive info for specific papers

### Usage

```python
from packages.core.connectors import SemanticScholarConnector

# With API key (recommended)
async with SemanticScholarConnector(api_key="your_key") as s2:
    # Search papers
    papers = await s2.search(
        query="self-driving cars",
        max_results=10,
        year="2023",  # Optional: "2023" or "2020-2023"
    )
    
    # Get specific paper details
    paper = await s2.get_paper_details("paper_id_123")
    if paper:
        print(f"Citations: {paper.citations}")

# Without API key (works but slower)
async with SemanticScholarConnector() as s2:
    papers = await s2.search("robotics", max_results=5)
```

### Response Fields
- `paper_id`: Semantic Scholar ID
- `source`: "semantic_scholar"
- `title`, `abstract`
- `authors`: List with affiliations if available
- `year`, `published_date`
- `venue`: Conference or journal name
- `url`: Semantic Scholar page
- `doi`: DOI if available
- `citations`: Citation count (**unique to S2**)

## Rate Limiting

### Per-Minute Rate Limits

Each connector enforces rate limits automatically:

| Connector | With API Key | Without API Key |
|-----------|--------------|-----------------|
| arXiv | 180/min | 180/min (no key needed) |
| Semantic Scholar | 20/min | 2/min |

When rate limit is reached, the connector automatically waits before proceeding.

### Per-Request Throttling (Production Hardening)

To respect API provider limits, connectors implement **per-request throttling** with configurable minimum intervals:

```bash
# Environment variables (in .env)
ARXIV_MIN_INTERVAL_SECONDS=3.0        # Default: 3 seconds between arXiv requests
SEMSCHOLAR_MIN_INTERVAL_SECONDS=1.0   # Default: 1 second between Semantic Scholar requests
```

**How it works:**
- Tracks time of last request
- If next request comes too soon, sleeps for remaining interval
- Adds small random jitter (0-0.1s) to prevent synchronized bursts
- Combines with per-minute limits for comprehensive protection

```python
# Rate limiting + throttling is automatic - no configuration needed in code
async with ArxivConnector() as arxiv:
    # These requests will be throttled (min 3s between each)
    for query in ["query1", "query2", "query3"]:
        papers = await arxiv.search(query)
        # Automatic wait ensures compliance with rate limits
```

### 429 Retry Handling

Connectors automatically handle `429 Too Many Requests` responses:

1. **Detect 429**: HTTP status code indicates rate limit exceeded
2. **Check Retry-After**: Read `Retry-After` header if present
3. **Wait**: Sleep for specified duration (+ small jitter)
4. **Retry**: Attempt request again (up to 3 times total)
5. **Exponential Backoff**: 2-10 second backoff between retries

**No manual intervention required** - all retry logic is built into the BaseConnector.
```

## Caching with Redis

Enable caching to avoid redundant API calls:

```python
import redis.asyncio as redis
from packages.core.connectors import ArxivConnector

# Create Redis client
redis_client = redis.from_url("redis://localhost:6379/0")

# Pass to connector
async with ArxivConnector(redis_client=redis_client, cache_ttl=3600) as arxiv:
    # First call hits API
    papers1 = await arxiv.search("quantum")
    
    # Second call uses cache (within TTL)
    papers2 = await arxiv.search("quantum")  # Cache hit!

await redis_client.close()
```

**Cache TTL**: 1 hour by default (3600 seconds)

## Retry & Timeout Configuration

```python
from packages.core.connectors import ArxivConnector

# Custom timeout (default: 30 seconds)
async with ArxivConnector(timeout=60.0) as arxiv:
    papers = await arxiv.search("complex query")

# Retries are automatic with exponential backoff:
# - 3 attempts max
# - 2-10 second backoff
# - Retries on timeout and network errors
```

## Normalized Paper Model

All connectors return `NormalizedPaper` objects with consistent fields:

```python
from packages.core.connectors import NormalizedPaper

# Common fields across all sources
paper = NormalizedPaper(
    paper_id="unique_id",
    source="arxiv" | "semantic_scholar",
    title="Paper Title",
    abstract="Abstract text...",
    authors=[Author(name="Alice")],
    year=2023,
    venue="Conference/Journal",
    doi="10.1234/example",
    url="https://...",
    citations=45,
    published_date=datetime(...),
    raw_json={...},  # Original API response
)

# Convert to database model
db_dict = paper.to_db_dict()
```

## Error Handling

```python
from packages.core.connectors import ConnectorError, RateLimitError

try:
    async with ArxivConnector() as arxiv:
        papers = await arxiv.search("query")
except RateLimitError as e:
    print(f"Rate limit exceeded: {e}")
except ConnectorError as e:
    print(f"Connector error: {e}")
except Exception as e:
    print(f"Unexpected error: {e}")
```

## CLI Examples

### Basic Search
```bash
$ python -m packages.core.cli.search --query "self driving urban" --limit 10

🚀 Aut Scholar - Paper Search
Query: self driving urban
Source: all
Limit: 10

🔍 Searching arXiv...
✅ arXiv: Found 10 papers
🔍 Searching Semantic Scholar...
✅ Semantic Scholar: Found 8 papers

====================================================================================================
Found 10 papers
====================================================================================================

1. Deep Learning for Autonomous Vehicles
   Source: semantic_scholar | Year: 2023 | Citations: 145
   Authors: John Doe, Jane Smith, Alice Johnson
   Venue: CVPR
   URL: https://semanticscholar.org/paper/abc123
   Abstract: This paper presents a comprehensive survey of deep learning techniques...

2. Urban Navigation for Self-Driving Cars
   Source: arxiv | Year: 2023 | Citations: 0
   Authors: Bob Wilson, Charlie Brown
   Venue: arXiv (cs.RO)
   URL: https://arxiv.org/abs/2301.12345
   Abstract: We propose a novel approach to urban navigation using reinforcement...
```

### JSON Output
```bash
$ python -m packages.core.cli.search --query "quantum" --limit 3 --format json

[
  {
    "paper_id": "2301.12345",
    "source": "arxiv",
    "title": "Quantum Key Distribution",
    "abstract": "...",
    "authors": [{"name": "Alice"}],
    "year": 2023,
    "citations": 0,
    "url": "https://arxiv.org/abs/2301.12345"
  }
]
```

### Specific Source
```bash
# arXiv only
$ python -m packages.core.cli.search --query "physics" --source arxiv

# Semantic Scholar only
$ python -m packages.core.cli.search --query "ML" --source semantic_scholar
```

## Testing

Run connector tests:

```bash
# All connector tests
pytest tests/test_connectors.py -v

# Specific test class
pytest tests/test_connectors.py::TestArxivConnector -v

# With coverage
pytest tests/test_connectors.py --cov=packages.core.connectors
```

## Configuration

Set API keys in `.env`:

```bash
# Optional: Semantic Scholar API key (improves rate limits)
SEMANTIC_SCHOLAR_API_KEY=your_key_here
```

## Best Practices

1. **Use async context managers** for automatic cleanup:
   ```python
   async with ArxivConnector() as connector:
       papers = await connector.search("query")
   # Connector automatically closed
   ```

2. **Enable Redis caching** for production:
   ```python
   redis_client = redis.from_url(settings.redis_url)
   connector = ArxivConnector(redis_client=redis_client)
   ```

3. **Handle errors gracefully**:
   ```python
   try:
       papers = await connector.search("query")
   except ConnectorError as e:
       # Log error, use fallback, etc.
       pass
   ```

4. **Configure rate limits** for production workloads:
   ```bash
   # Adjust in .env based on your API quotas
   ARXIV_MIN_INTERVAL_SECONDS=3.0
   SEMSCHOLAR_MIN_INTERVAL_SECONDS=1.0
   ```

5. **Use Semantic Scholar API key** for better rate limits

6. **Batch searches** when possible to minimize API calls

## Troubleshooting

### Rate Limit Errors
```
⏱️ Rate limit reached, waiting 45.2s...
```
**Solution**: Reduce request frequency or use API keys

### Timeout Errors
```
ConnectorError: Request timeout
```
**Solution**: Increase timeout or check network connection

### Cache Issues
```
⚠️ Cache write error: Connection refused
```
**Solution**: Ensure Redis is running (`make up`)

---

For more details, see the [source code](packages/core/connectors/).
