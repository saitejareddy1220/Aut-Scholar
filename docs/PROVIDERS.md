# Model Provider Abstraction Guide

## Overview

The provider abstraction layer decouples the codebase from specific AI/ML vendor APIs, making it easy to:
- Switch between different AI providers
- Test code without real API calls
- Add new providers without changing application logic

## Architecture

```
Application Code
       ↓
BaseProvider (Interface)
       ↓
┌──────┴──────┬──────────┐
│             │          │
BytezProvider MockProvider  FutureProvider
```

## Provider Interface

All providers implement these methods:

### 1. **plan(goal) → ResearchPlan**
Generate a research plan from a goal.

```python
plan = await provider.plan(
    goal="Survey quantum computing for cryptography",
    max_papers=20,
    sources=["arxiv", "semantic_scholar"],
)

# Returns:
# ResearchPlan(
#     goal="...",
#     search_queries=["quantum crypto", "QKD"],
#     date_range={"start": 2020, "end": 2024},
#     max_papers=20,
#     sources=["arxiv", "semantic_scholar"],
#     focus_areas=["QKD", "lattice crypto"],
#     exclusions=["quantum annealing"],
# )
```

### 2. **summarize(text) → str**
Summarize long text.

```python
summary = await provider.summarize(
    text="Long research paper abstract...",
    max_length=100,
)

# Returns: "Concise summary of the text..."
```

### 3. **classify(text, labels) → ClassificationResult**
Zero-shot text classification.

```python
result = await provider.classify(
    text="This paper discusses deep learning for autonomous vehicles",
    labels=["machine_learning", "robotics", "computer_vision"],
)

# Returns:
# ClassificationResult(
#     label="machine_learning",
#     score=0.85,
#     all_scores={
#         "machine_learning": 0.85,
#         "computer_vision": 0.72,
#         "robotics": 0.45,
#     }
# )
```

### 4. **embed(texts) → List[EmbeddingResult]**
Generate vector embeddings.

```python
results = await provider.embed([
    "First document text",
    "Second document text",
])

# Returns:
# [
#     EmbeddingResult(
#         text="First document text",
#         embedding=[0.1, 0.2, ..., 0.8],  # 768 dims
#         model="bytez-embed-v1"
#     ),
#     ...
# ]
```

## Using MockProvider for Testing

```python
from packages.core.providers import MockProvider

async def test_my_function():
    # Use mock provider instead of real API
    provider = MockProvider()
    
    # Get fake but realistic responses
    plan = await provider.plan("test goal")
    assert len(plan.search_queries) > 0
    
    # No real API calls made!
```

### Configurable Failure Testing

```python
from packages.core.providers import MockProvider, ProviderErrorType

# Test error handling
provider = MockProvider(
    should_fail=True,
    failure_type=ProviderErrorType.TIMEOUT,
)

with pytest.raises(ProviderError) as exc:
    await provider.plan("test")

assert exc.value.error_type == ProviderErrorType.TIMEOUT
```

## Using BytezProvider (Stubs)

```python
from packages.core.providers import BytezProvider

async with BytezProvider(api_key="your_key") as provider:
    # TODO: Implement actual API calls
    # Currently raises NotImplementedError with implementation hints
    
    plan = await provider.plan("research goal")
```

### Implementing BytezProvider

In `bytez_provider.py`, replace TODO stubs with actual API calls:

```python
async def plan(self, goal: str, **kwargs) -> ResearchPlan:
    # TODO: Replace this with actual Bytez API call
    payload = {
        "goal": goal,
        "max_papers": kwargs.get("max_papers", 10),
    }
    
    response = await self._make_request("POST", "/research/plan", json=payload)
    
    return ResearchPlan(
        goal=goal,
        search_queries=response["search_queries"],
        date_range=response.get("date_range"),
        # ... map other fields
    )
```

## Error Handling

All providers raise `ProviderError` with structured error types:

```python
from packages.core.providers import ProviderError, ProviderErrorType

try:
    plan = await provider.plan("goal")
except ProviderError as e:
    if e.error_type == ProviderErrorType.AUTHENTICATION:
        print("API key invalid")
    elif e.error_type == ProviderErrorType.RATE_LIMIT:
        print("Rate limit exceeded")
    elif e.error_type == ProviderErrorType.TIMEOUT:
        print("Request timed out")
    else:
        print(f"Error: {e.message}")
```

### Error Types

- `AUTHENTICATION` - Invalid API key
- `RATE_LIMIT` - Too many requests
- `TIMEOUT` - Request took too long
- `INVALID_REQUEST` - Bad request data
- `INVALID_RESPONSE` - Unexpected API response
- `SERVICE_UNAVAILABLE` - API server error
- `UNKNOWN` - Other errors

## Adding a New Provider

1. **Create provider class**:
```python
from packages.core.providers.base import BaseProvider

class MyProvider(BaseProvider):
    @property
    def name(self) -> str:
        return "my_provider"
    
    async def plan(self, goal: str, **kwargs) -> ResearchPlan:
        # Implement using your API
        pass
    
    # Implement other methods...
```

2. **Add to `__init__.py`**:
```python
from packages.core.providers.my_provider import MyProvider

__all__ = [..., "MyProvider"]
```

3. **Write tests**:
```python
def test_my_provider():
    provider = MyProvider(api_key="test")
    plan = await provider.plan("goal")
    assert isinstance(plan, ResearchPlan)
```

## Best Practices

### 1. Use Context Managers
```python
async with BytezProvider(api_key=key) as provider:
    plan = await provider.plan("goal")
# Automatic cleanup
```

### 2. Use MockProvider in Tests
```python
@pytest.fixture
def provider():
    return MockProvider(seed=42)  # Deterministic responses

async def test_feature(provider):
    result = await provider.plan("test goal")
    assert result.goal == "test goal"
```

### 3. Handle Errors Gracefully
```python
try:
    plan = await provider.plan(goal)
except ProviderError as e:
    logger.error(f"Provider error: {e.message}")
    # Use fallback or retry
```

### 4. Configure Retries and Timeouts
```python
provider = BytezProvider(
    api_key=key,
    timeout=60.0,      # 60 second timeout
    max_retries=5,     # Retry up to 5 times
)
```

## Integration Example

```python
from packages.core.providers import BytezProvider, MockProvider
from packages.core.config import settings

# Factory function
def get_provider(use_mock: bool = False):
    if use_mock:
        return MockProvider()
    else:
        return BytezProvider(api_key=settings.bytez_api_key)

# Usage in application
async def process_research_request(goal: str):
    async with get_provider() as provider:
        # Generate plan
        plan = await provider.plan(goal)
        
        # Execute searches using plan.search_queries
        # ...
        
        # Classify papers
        for paper in papers:
            category = await provider.classify(
                paper.abstract,
                labels=["relevant", "not_relevant"],
            )
        
        # Generate embeddings
        embeddings = await provider.embed(
            [paper.abstract for paper in papers]
        )
        
        # Summarize findings
        summary = await provider.summarize(report_text)
```

## Testing Your Integration

```python
import pytest
from packages.core.providers import MockProvider

@pytest.mark.asyncio
async def test_research_workflow():
    """Test full workflow with mock provider"""
    provider = MockProvider()
    
    # Test plan generation
    plan = await provider.plan("quantum computing")
    assert len(plan.search_queries) > 0
    
    # Test classification
    result = await provider.classify(
        "text about ML",
        ["ml", "physics"],
    )
    assert result.label in ["ml", "physics"]
    
    # Test embedding
    embeddings = await provider.embed(["text1", "text2"])
    assert len(embeddings) == 2
    assert len(embeddings[0].embedding) == 768
```

## Configuration

Set API keys in `.env`:

```bash
# Bytez API key
BYTEZ_API_KEY=your_bytez_api_key_here
```

Or pass directly:

```python
provider = BytezProvider(api_key="your_key_here")
```

## Troubleshooting

### ProviderError: Authentication Failed
- Check API key is set correctly
- Verify key hasn't expired

### NotImplementedError
- BytezProvider methods have TODO stubs
- Replace stubs with actual API implementation

### Timeout Errors
- Increase timeout: `BytezProvider(timeout=60.0)`
- Check network connectivity

---

For implementation details, see:
- `packages/core/providers/base.py` - Interface
- `packages/core/providers/bytez_provider.py` - Bytez implementation
- `packages/core/providers/mock_provider.py` - Mock for testing
- `tests/test_providers.py` - Test examples
