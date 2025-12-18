"""Base connector class with common functionality"""

import asyncio
import hashlib
import json
from abc import ABC, abstractmethod
from datetime import datetime, timedelta
from typing import Any, List, Optional

import httpx
import redis.asyncio as redis
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from packages.core.connectors.models import NormalizedPaper


class ConnectorError(Exception):
    """Base exception for connector errors"""

    pass


class RateLimitError(ConnectorError):
    """Rate limit exceeded"""

    pass


class BaseConnector(ABC):
    """
    Base class for API connectors with common functionality:
    - Rate limiting
    - Retries with exponential backoff
    - Request timeouts
    - Redis caching
    """

    def __init__(
        self,
        redis_client: Optional[redis.Redis] = None,
        rate_limit: int = 10,  # requests per minute
        timeout: float = 30.0,  # seconds
        cache_ttl: int = 3600,  # seconds (1 hour)
        min_request_interval: float = 0.0,  # minimum seconds between requests
    ):
        """
        Initialize base connector.

        Args:
            redis_client: Redis client for caching
            rate_limit: Maximum requests per minute
            timeout: Request timeout in seconds
            cache_ttl: Cache time-to-live in seconds
            min_request_interval: Minimum seconds between requests (0 = disabled)
        """
        self.redis_client = redis_client
        self.rate_limit = rate_limit
        self.timeout = timeout
        self.cache_ttl = cache_ttl
        self.min_request_interval = min_request_interval

        # Rate limiting state
        self._request_times: List[datetime] = []
        self._last_request_time: Optional[float] = None

        # HTTP client
        self.http_client = httpx.AsyncClient(
            timeout=httpx.Timeout(timeout),
            follow_redirects=True,
        )

    @property
    @abstractmethod
    def name(self) -> str:
        """Connector name for logging and caching"""
        pass

    async def close(self):
        """Clean up resources"""
        await self.http_client.aclose()

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()

    def _get_cache_key(self, endpoint: str, params: dict) -> str:
        """Generate cache key from endpoint and parameters"""
        params_str = json.dumps(params, sort_keys=True)
        hash_obj = hashlib.md5(f"{self.name}:{endpoint}:{params_str}".encode())
        return f"connector:{self.name}:{hash_obj.hexdigest()}"

    async def _get_cached(self, cache_key: str) -> Optional[Any]:
        """Get cached response"""
        if not self.redis_client:
            return None

        try:
            cached = await self.redis_client.get(cache_key)
            if cached:
                return json.loads(cached)
        except Exception as e:
            print(f"⚠️  Cache read error: {e}")

        return None

    async def _set_cached(self, cache_key: str, data: Any):
        """Set cached response"""
        if not self.redis_client:
            return

        try:
            await self.redis_client.setex(
                cache_key,
                self.cache_ttl,
                json.dumps(data),
            )
        except Exception as e:
            print(f"⚠️  Cache write error: {e}")

    async def _check_rate_limit(self):
        """Check and enforce rate limiting (per-minute + per-request throttling)"""
        # Per-request throttling (minimum interval between requests)
        if self.min_request_interval > 0 and self._last_request_time is not None:
            import time
            elapsed = time.time() - self._last_request_time
            if elapsed < self.min_request_interval:
                wait_time = self.min_request_interval - elapsed
                # Add small jitter to avoid bursts
                import random
                jitter = random.uniform(0, 0.1)
                total_wait = wait_time + jitter
                print(f"⏱️  Throttling: waiting {total_wait:.2f}s (min interval: {self.min_request_interval}s)")
                await asyncio.sleep(total_wait)
        
        # Per-minute rate limiting (existing logic)
        now = datetime.utcnow()
        one_minute_ago = now - timedelta(minutes=1)

        # Remove old requests
        self._request_times = [t for t in self._request_times if t > one_minute_ago]

        # Check if rate limit exceeded
        if len(self._request_times) >= self.rate_limit:
            # Calculate wait time
            oldest = self._request_times[0]
            wait_seconds = 60 - (now - oldest).total_seconds()

            if wait_seconds > 0:
                print(f"⏱️  Rate limit reached, waiting {wait_seconds:.1f}s...")
                await asyncio.sleep(wait_seconds)
                # Recursively check again
                await self._check_rate_limit()

        # Record this request
        self._request_times.append(now)
        
        # Update last request time for throttling
        import time
        self._last_request_time = time.time()

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((httpx.TimeoutException, httpx.NetworkError)),
    )
    async def _make_request(
        self,
        method: str,
        url: str,
        **kwargs,
    ) -> httpx.Response:
        """
        Make HTTP request with rate limiting and retries.

        Args:
            method: HTTP method (GET, POST, etc.)
            url: Request URL
            **kwargs: Additional arguments for httpx

        Returns:
            HTTP response

        Raises:
            ConnectorError: On request failure
        """
        # Enforce rate limit
        await self._check_rate_limit()

        try:
            response = await self.http_client.request(method, url, **kwargs)
            response.raise_for_status()
            return response
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 429:
                raise RateLimitError(f"Rate limit exceeded: {e}")
            raise ConnectorError(f"HTTP error {e.response.status_code}: {e}")
        except httpx.TimeoutException as e:
            raise ConnectorError(f"Request timeout: {e}")
        except Exception as e:
            raise ConnectorError(f"Request failed: {e}")

    @abstractmethod
    async def search(
        self,
        query: str,
        max_results: int = 10,
        **kwargs,
    ) -> List[NormalizedPaper]:
        """
        Search for papers.

        Args:
            query: Search query
            max_results: Maximum number of results
            **kwargs: Additional connector-specific parameters

        Returns:
            List of normalized papers
        """
        pass
