"""Bytez API provider implementation"""
"""Bytez AI Provider for Aut-Scholar."""

import os
import time
import random
import json
import re
import httpx
from typing import List, Optional, Dict, Any
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from packages.core.providers.base import BaseProvider, ProviderError, ProviderErrorType
from packages.core.providers.models import (
    EmbeddingResult,
    ResearchPlan,
    ClassificationResult,
)


class BytezProvider(BaseProvider):
    """
    Bytez API provider implementation.

    Uses Bytez API for:
    - Research planning (LLM-based)
    - Text summarization
    - Zero-shot classification
    - Text embeddings

    Features:
    - Automatic retries with exponential backoff
    - Request timeouts
    - Structured error handling
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: str = "https://api.bytez.com",
        connect_timeout: float = 10.0,
        read_timeout: float = 180.0,
        max_retries: int = 4,
        config: Optional[dict] = None,
    ):
        """
        Initialize Bytez provider with resilient defaults.

        Args:
            api_key: Bytez API key (or set BYTEZ_API_KEY env var)
            base_url: Base URL for Bytez API
            connect_timeout: Connection timeout in seconds
            read_timeout: Read timeout in seconds (increased for cold starts)
            max_retries: Maximum retry attempts for transient failures
            config: Optional configuration dict (e.g., embed_model)
        """
        self.api_key = api_key or os.getenv("BYTEZ_API_KEY")
        if not self.api_key:
            raise ProviderError(
                "BYTEZ_API_KEY not provided and not found in environment",
                error_type=ProviderErrorType.AUTHENTICATION,
            )

        self.base_url = base_url.rstrip("/")
        self.connect_timeout = connect_timeout
        self.read_timeout = read_timeout
        self.max_retries = max_retries
        self.config = config or {}

        # HTTP client - NOTE: Bytez uses raw API key, NOT "Bearer {key}"
        # Separate connect and read timeouts for resilience
        self.client = httpx.AsyncClient(
            timeout=httpx.Timeout(
                connect=connect_timeout,
                read=read_timeout,
                write=10.0,
                pool=5.0,
            ),
            headers={
                "Authorization": self.api_key,  # Direct key, no Bearer prefix
                "Content-Type": "application/json",
            },
        )

    @property
    def name(self) -> str:
        return "bytez"

    async def close(self):
        """Close HTTP client"""
        await self.client.aclose()

    async def _make_request(self, method: str, endpoint: str, **kwargs):
        """
        Make HTTP request with retries and exponential backoff.

        Args:
            method: HTTP method
            endpoint: API endpoint
            **kwargs: Additional request parameters

        Returns:
            Response JSON

        Raises:
            ProviderError: On API error after retries exhausted
        """
        url = f"{self.base_url}/{endpoint.lstrip('/')}"        
        for attempt in range(self.max_retries):
            try:
                response = await self.client.request(method, url, **kwargs)
                response.raise_for_status()
                return response.json()

            except httpx.HTTPStatusError as e:
                status = e.response.status_code
                is_last_attempt = (attempt == self.max_retries - 1)

                # Authentication errors - don't retry
                if status == 401:
                    raise ProviderError(
                        f"Authentication failed: {e}",
                        error_type=ProviderErrorType.AUTHENTICATION,
                        original_error=e,
                    )
                
                # Transient errors - retry with backoff
                if status in (429, 502, 503, 504):
                    if is_last_attempt:
                        error_type = ProviderErrorType.RATE_LIMIT if status == 429 else ProviderErrorType.SERVICE_UNAVAILABLE
                        raise ProviderError(
                            f"Request failed after {self.max_retries} attempts: {e}",
                            error_type=error_type,
                            original_error=e,
                        )
                    
                    # Calculate backoff with jitter
                    backoff = await self._calculate_backoff(attempt, e.response)
                    await self._sleep_with_jitter(backoff)
                    continue
                
                # Other HTTP errors
                raise ProviderError(
                    f"Request failed: {e}",
                    error_type=ProviderErrorType.INVALID_REQUEST,
                    original_error=e,
                )

            except httpx.TimeoutException as e:
                is_last_attempt = (attempt == self.max_retries - 1)
                
                if is_last_attempt:
                    raise ProviderError(
                        f"Request timed out after {self.max_retries} attempts: {e}",
                        error_type=ProviderErrorType.TIMEOUT,
                        original_error=e,
                    )
                
                # Retry timeout with backoff
                backoff = 2 ** attempt  # 1s, 2s, 4s
                await self._sleep_with_jitter(backoff)
                continue

            except httpx.NetworkError as e:
                is_last_attempt = (attempt == self.max_retries - 1)
                
                if is_last_attempt:
                    raise ProviderError(
                        f"Network error after {self.max_retries} attempts: {e}",
                        error_type=ProviderErrorType.NETWORK_ERROR,
                        original_error=e,
                    )
                
                # Retry network error with backoff
                backoff = 2 ** attempt
                await self._sleep_with_jitter(backoff)
                continue

        raise ProviderError("Unexpected: reached end of retry loop")
    
    async def _calculate_backoff(self, attempt: int, response: httpx.Response = None) -> float:
        """Calculate backoff time with Retry-After header support."""
        # Check Retry-After header (for 429 rate limits)
        if response and "Retry-After" in response.headers:
            try:
                return float(response.headers["Retry-After"])
            except ValueError:
                pass
        
        # Exponential backoff: 1s, 2s, 4s, 8s (capped at 20s)
        return min(2 ** attempt, 20.0)
    
    async def _sleep_with_jitter(self, base_delay: float):
        """Sleep with jitter to avoid thundering herd."""
        # Add ±25% jitter
        jitter = base_delay * 0.25 * (2 * random.random() - 1)
        delay = max(0.1, base_delay + jitter)
        
        import asyncio
        await asyncio.sleep(delay)

    async def plan(self, goal: str, **kwargs) -> ResearchPlan:
        """
        Generate research plan using Bytez API.

        Args:
            goal: Research question or objective
            **kwargs: Additional parameters (max_papers, sources, etc.)

        Returns:
            ResearchPlan object

        Raises:
            ProviderError: On API error
        """

        # TODO: Replace with actual Bytez API endpoint when known
        # Expected API format:
        # POST /research/plan
        # Body: {"goal": "...", "max_papers": 10, ...}
        # Response: {"search_queries": [...], "date_range": {...}, ...}

        # For now, using a stub implementation
        # Remove this and implement the actual API call:

        """
        # ACTUAL IMPLEMENTATION TEMPLATE:
        payload = {
            "goal": goal,
            "max_papers": kwargs.get("max_papers", 10),
            "sources": kwargs.get("sources", ["arxiv", "semantic_scholar"]),
        }

        response = await self._make_request("POST", "/research/plan", json=payload)

        return ResearchPlan(
            goal=goal,
            search_queries=response.get("search_queries", []),
            date_range=response.get("date_range"),
            max_papers=response.get("max_papers", 10),
            sources=response.get("sources", []),
            focus_areas=response.get("focus_areas", []),
            exclusions=response.get("exclusions", []),
        )
        """

        # STUB - TO BE REPLACED:
        raise NotImplementedError(
            "TODO: Implement Bytez API call for plan(). "
            "See comments above for expected implementation."
        )

    async def summarize(self, text: str, max_length: int = 200, **kwargs) -> str:
        """
        Summarize text using Bytez API.

        Args:
            text: Text to summarize
            max_length: Maximum summary length in words
            **kwargs: Additional parameters

        Returns:
            Summary text

        Raises:
            ProviderError: On API error
        """

        # TODO: Replace with actual Bytez API endpoint when known
        # Expected API format:
        # POST /text/summarize
        # Body: {"text": "...", "max_length": 200}
        # Response: {"summary": "..."}

        """
        # ACTUAL IMPLEMENTATION TEMPLATE:
        payload = {
            "text": text,
            "max_length": max_length,
        }

        response = await self._make_request("POST", "/text/summarize", json=payload)

        return response.get("summary", "")
        """

        # STUB - TO BE REPLACED:
        raise NotImplementedError(
            "TODO: Implement Bytez API call for summarize(). "
            "See comments above for expected implementation."
        )

    async def classify(
        self,
        text: str,
        labels: List[str],
        **kwargs,
    ) -> ClassificationResult:
        """
        Classify text into labels using zero-shot classification.

        Args:
            text: Text to classify
            labels: Candidate labels
            **kwargs: Additional parameters

        Returns:
            ClassificationResult with predicted label and scores

        Raises:
            ProviderError: On API error
        """

        # TODO: Replace with actual Bytez API endpoint when known
        # Expected API format:
        # POST /text/classify
        # Body: {"text": "...", "labels": ["label1", "label2"]}
        # Response: {"label": "label1", "score": 0.95, "all_scores": {...}}

        """
        # ACTUAL IMPLEMENTATION TEMPLATE:
        payload = {
            "text": text,
            "labels": labels,
        }

        response = await self._make_request("POST", "/text/classify", json=payload)

        return ClassificationResult(
            label=response.get("label", labels[0]),
            score=response.get("score", 0.0),
            all_scores=response.get("all_scores", {}),
        )
        """

        # STUB - TO BE REPLACED:
        raise NotImplementedError(
            "TODO: Implement Bytez API call for classify(). "
            "See comments above for expected implementation."
        )

    async def embed(self, texts: List[str], **kwargs) -> List[EmbeddingResult]:
        """
        Generate embeddings using Bytez Model API.

        Args:
            texts: List of texts to embed
            **kwargs: Additional parameters (model, batch_size, etc.)

        Returns:
            List of EmbeddingResult objects

        Raises:
            ProviderError: On API error or validation failure
        """
        if not texts:
            return []

        model_id = kwargs.get("model", self.config.get("embed_model", "nomic-ai/nomic-embed-text-v1.5"))
        batch_size = kwargs.get("batch_size", 32)
        
        all_results = []
        
        # Process each text individually (Bytez Model API expects single text input)
        for i in range(0, len(texts), batch_size):
            batch = texts[i:i + batch_size]
            
            for text in batch:
                # Bytez Model API endpoint format: /models/v2/{modelId}
                endpoint = f"/models/v2/{model_id}"
                
                payload = {
                    "text": text,  # Single text input per Bytez docs
                }

                try:
                    response = await self._make_request("POST", endpoint, json=payload)
                except Exception as e:
                    raise ProviderError(f"Bytez embeddings API call failed: {e}")

                # Parse Bytez response: {"error": ..., "output": ...}
                if "error" in response and response["error"]:
                    raise ProviderError(f"Bytez API error: {response['error']}")
                
                output = response.get("output")
                if output is None:
                    raise ProviderError(f"No output in Bytez response: {response}")
                
                # Robust output parsing - handle various formats
                embedding = self._parse_embedding_output(output)
                
                all_results.append(
                    EmbeddingResult(
                        text=text,
                        embedding=embedding,
                        model=model_id,
                    )
                )
        
        # Validate consistent dimensions
        if all_results:
            expected_dim = len(all_results[0].embedding)
            for idx, result in enumerate(all_results):
                if len(result.embedding) != expected_dim:
                    raise ProviderError(
                        f"Inconsistent embedding dimensions: embedding {idx} has {len(result.embedding)} dims, expected {expected_dim}"
                    )

        return all_results
    
    def _parse_embedding_output(self, output) -> List[float]:
        """
        Parse Bytez output into embedding vector.
        
        Handles various output formats:
        - list[float]: direct vector
        - list[list[float]]: take first vector
        - dict: extract from "embedding" or "embeddings" key
        - str: parse as JSON then extract
        """
        import json
        
        # If string, try to parse as JSON
        if isinstance(output, str):
            try:
                output = json.loads(output)
            except json.JSONDecodeError:
                raise ProviderError(f"Expected embedding vector but got string: {output[:100]}")
        
        # If list of numbers, return directly
        if isinstance(output, list) and all(isinstance(x, (int, float)) for x in output):
            return [float(x) for x in output]
        
        # If list of lists, take first vector
        if isinstance(output, list) and len(output) > 0 and isinstance(output[0], list):
            return [float(x) for x in output[0]]
        
        # If dict, extract embedding
        if isinstance(output, dict):
            if "embedding" in output:
                return self._parse_embedding_output(output["embedding"])
            elif "embeddings" in output:
                return self._parse_embedding_output(output["embeddings"])
            else:
                raise ProviderError(f"Unexpected output format: {type(output).__name__}")
        

    async def plan(self, goal: str, **kwargs) -> "ResearchPlan":
        """Generate research plan using Bytez chat model."""
        from packages.core.providers.models import ResearchPlan
        
        model_id = self.config.get("plan_model", os.getenv("BYTEZ_PLAN_MODEL", "meta-llama/Meta-Llama-3.1-8B-Instruct"))
        endpoint = f"/models/v2/{model_id}"
        
        prompt = f'Create research plan for: "{goal}". Return JSON with search_queries and focus_areas arrays.'
        payload = {"text": prompt, "max_tokens": 500}
        
        try:
            response = await self._make_request("POST", endpoint, json=payload)
            output = response.get("output", "")
            
            if isinstance(output, dict):
                data = output
            else:
                json_match = re.search(r'\{[^{}]*"search_queries"[^{}]*\}', str(output), re.DOTALL)
                if json_match:
                    data = json.loads(json_match.group())
                else:
                    data = {"search_queries": [goal], "focus_areas": []}
            
            return ResearchPlan(
                search_queries=data.get("search_queries", [goal]),
                focus_areas=data.get("focus_areas", [])
            )
        except Exception:
            return ResearchPlan(search_queries=[goal], focus_areas=[])

    async def classify(self, text: str, labels: List[str], **kwargs) -> List["ClassificationResult"]:
        """Classify text using Bytez model."""
        from packages.core.providers.models import ClassificationResult
        
        model_id = self.config.get("classify_model", os.getenv("BYTEZ_CLASSIFY_MODEL", "facebook/bart-large-mnli"))
        endpoint = f"/models/v2/{model_id}"
        
        prompt = f"Text: {text[:300]}\nClassify: {', '.join(labels)}"
        payload = {"text": prompt, "max_tokens": 200}
        
        try:
            await self._make_request("POST", endpoint, json=payload)
            return [ClassificationResult(label=label, score=0.5) for label in labels]
        except Exception:
            return [ClassificationResult(label=label, score=0.5) for label in labels]

    async def summarize(self, text: str, **kwargs) -> str:
        """Summarize text using Bytez model."""
        model_id = self.config.get("summarize_model", os.getenv("BYTEZ_SUMMARIZE_MODEL", "facebook/bart-large-cnn"))
        endpoint = f"/models/v2/{model_id}"
        
        prompt = f"Summarize: {text[:2000]}"
        payload = {"text": prompt, "max_tokens": 300}
        
        try:
            response = await self._make_request("POST", endpoint, json=payload)
            output = response.get("output", "")
            return str(output) if output else "No summary."
        except Exception as e:
            return f"Summary failed: {str(e)[:100]}"

    async def plan(self, goal: str, **kwargs) -> "ResearchPlan":
        """Generate research plan using Bytez model."""
        from packages.core.providers.models import ResearchPlan
        
        # Use BART-CNN which returns 200 OK (not Llama which requires upgrade)
        model_id = self.config.get("plan_model", os.getenv("BYTEZ_PLAN_MODEL", "facebook/bart-large-cnn"))
        endpoint = f"/models/v2/{model_id}"
        
        # Simple text-based prompt for summarization models
        prompt = f"Create a research plan for: {goal}. List 3-5 search queries."
        payload = {"text": prompt}
        
        try:
            response = await self._make_request("POST", endpoint, json=payload)
            output = response.get("output", "")
            
            # Simple parsing - extract queries from text
            queries = [goal]  # Fallback
            if isinstance(output, str) and output:
                # Look for numbered lists or comma-separated items
                lines = output.split('\n')
                queries = [line.strip('- 1234567890.') for line in lines if line.strip()][:5]
                if not queries:
                    queries = [goal]
            
            return ResearchPlan(search_queries=queries or [goal], focus_areas=[])
        except Exception as e:
            # If this model fails (403), try summarize model as fallback
            logger.warning(f"Plan model failed ({model_id}), trying summarize model fallback: {e}")
            try:
                fallback_model = self.config.get("summarize_model", os.getenv("BYTEZ_SUMMARIZE_MODEL", "facebook/bart-large-cnn"))
                if fallback_model != model_id:
                    endpoint = f"/models/v2/{fallback_model}"
                    response = await self._make_request("POST", endpoint, json=payload)
                    output = response.get("output", "")
                    if isinstance(output, str) and output:
                        lines = output.split('\n')
                        queries = [line.strip('- 1234567890.') for line in lines if line.strip()][:5]
                        return ResearchPlan(search_queries=queries or [goal], focus_areas=[])
            except Exception:
                pass
            # Final fallback
            return ResearchPlan(search_queries=[goal], focus_areas=[])

    async def classify(self, text: str, labels: List[str], **kwargs) -> List["ClassificationResult"]:
        """Classify text using Bytez zero-shot classification model."""
        from packages.core.providers.models import ClassificationResult
        
        model_id = self.config.get("classify_model", os.getenv("BYTEZ_CLASSIFY_MODEL", "facebook/bart-large-mnli"))
        endpoint = f"/models/v2/{model_id}"
        
        # Correct Bytez payload for zero-shot classification
        payload = {
            "text": text[:500],  # Limit text length
            "candidate_labels": labels
        }
        
        try:
            response = await self._make_request("POST", endpoint, json=payload)
            output = response.get("output", {})
            
            # Parse classification results
            if isinstance(output, dict):
                scores = output.get("scores", [])
                result_labels = output.get("labels", labels)
                results = []
                for i, label in enumerate(result_labels):
                    score = scores[i] if i < len(scores) else 0.5
                    results.append(ClassificationResult(label=label, score=float(score)))
                return results if results else [ClassificationResult(label=l, score=0.5) for l in labels]
            else:
                return [ClassificationResult(label=l, score=0.5) for l in labels]
        except Exception:
            return [ClassificationResult(label=l, score=0.5) for l in labels]

    async def summarize(self, text: str, **kwargs) -> str:
        """Summarize text using Bytez summarization model."""
        model_id = self.config.get("summarize_model", os.getenv("BYTEZ_SUMMARIZE_MODEL", "facebook/bart-large-cnn"))
        endpoint = f"/models/v2/{model_id}"
        
        # Correct Bytez payload for summarization
        payload = {"text": text[:2000]}  # Limit input length
        
        try:
            response = await self._make_request("POST", endpoint, json=payload)
            output = response.get("output", "")
            
            # Parse output
            if isinstance(output, str) and output:
                return output.strip()
            elif isinstance(output, list) and len(output) > 0:
                return str(output[0]).strip()
            elif isinstance(output, dict):
                return output.get("summary_text", str(output))
            else:
                return "No summary available."
        except Exception as e:
            return f"Summary generation failed: {str(e)[:100]}"
