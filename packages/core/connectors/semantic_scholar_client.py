"""Semantic Scholar API connector"""

from datetime import datetime
from typing import List, Optional

from packages.core.connectors.base import BaseConnector, ConnectorError
from packages.core.connectors.models import Author, NormalizedPaper


class SemanticScholarConnector(BaseConnector):
    """
    Semantic Scholar API connector.

    Docs: https://api.semanticscholar.org/

    Features:
    - Search papers by query
    - Fetch detailed paper information (citations, venue, year)
    - Graceful handling of missing API key
    - Rate limit: 100 requests/5min with key, 10 requests/5min without
    - Returns normalized paper objects
    """

    BASE_URL = "https://api.semanticscholar.org/graph/v1"

    def __init__(
        self,
        api_key: Optional[str] = None,
        **kwargs,
    ):
        """
        Initialize Semantic Scholar connector.

        Args:
            api_key: Optional API key (improves rate limits)
            **kwargs: Additional BaseConnector arguments
        """
        self.api_key = api_key

        # Set rate limit based on API key availability
        # With key: 100 req/5min = 20/min
        # Without key: 10 req/5min = 2/min
        if api_key:
            kwargs.setdefault("rate_limit", 20)
        else:
            kwargs.setdefault("rate_limit", 2)
            print("ℹ️  Semantic Scholar: No API key provided, using lower rate limits")

        super().__init__(**kwargs)

    @property
    def name(self) -> str:
        return "semantic_scholar"

    def _get_headers(self) -> dict:
        """Get headers including API key if available"""
        headers = {
            "User-Agent": "Aut-Scholar/1.0 (Research Tool)",
        }

        if self.api_key:
            headers["x-api-key"] = self.api_key

        return headers

    def _normalize_paper(self, data: dict) -> NormalizedPaper:
        """Convert Semantic Scholar response to NormalizedPaper"""

        # Extract authors
        authors = []
        for author_data in data.get("authors", []):
            author_name = author_data.get("name", "Unknown")
            authors.append(Author(name=author_name))

        # Extract year
        year = data.get("year")
        if year and isinstance(year, int):
            year = year
        else:
            year = None

        # Parse publication date if available
        pub_date = data.get("publicationDate")
        published_date = None
        if pub_date:
            try:
                published_date = datetime.fromisoformat(pub_date)
            except ValueError:
                pass

        # Get venue
        venue = None
        venue_data = data.get("venue")
        if venue_data:
            venue = venue_data if isinstance(venue_data, str) else None

        # Alternative venue from publicationVenue
        if not venue:
            pub_venue = data.get("publicationVenue", {})
            venue = pub_venue.get("name")

        return NormalizedPaper(
            paper_id=data.get("paperId", ""),
            source="semantic_scholar",
            title=data.get("title", "Untitled"),
            abstract=data.get("abstract"),
            authors=authors,
            year=year,
            venue=venue,
            doi=data.get("externalIds", {}).get("DOI"),
            url=data.get("url"),
            citations=data.get("citationCount", 0),
            published_date=published_date,
            raw_json=data,
        )

    async def search(
        self,
        query: str,
        max_results: int = 10,
        fields: Optional[List[str]] = None,
        year: Optional[str] = None,
        **kwargs,
    ) -> List[NormalizedPaper]:
        """
        Search Semantic Scholar for papers.

        Args:
            query: Search query
            max_results: Maximum number of results (max 100)
            fields: Fields to retrieve (default: comprehensive set)
            year: Year filter (e.g., "2023", "2020-2023")

        Returns:
            List of normalized papers

        Raises:
            ConnectorError: On API error
        """

        # Default fields if not specified
        if fields is None:
            fields = [
                "paperId",
                "title",
                "abstract",
                "authors",
                "year",
                "venue",
                "publicationVenue",
                "citationCount",
                "url",
                "publicationDate",
                "externalIds",
            ]

        # Build parameters
        params = {
            "query": query,
            "limit": min(max_results, 100),  # API max is 100
            "fields": ",".join(fields),
        }

        if year:
            params["year"] = year

        # Check cache
        cache_key = self._get_cache_key("search", params)
        cached_data = await self._get_cached(cache_key)

        if cached_data:
            print(f"✅ Cache hit for Semantic Scholar query: {query}")
            return [NormalizedPaper(**paper) for paper in cached_data]

        # Make request
        print(f"🔍 Searching Semantic Scholar: {query}")

        try:
            url = f"{self.BASE_URL}/paper/search"
            response = await self._make_request(
                "GET",
                url,
                params=params,
                headers=self._get_headers(),
            )

            data = response.json()

            # Parse results
            papers = []
            for item in data.get("data", []):
                try:
                    paper = self._normalize_paper(item)
                    papers.append(paper)
                except Exception as e:
                    print(f"⚠️  Failed to parse Semantic Scholar entry: {e}")
                    continue

            # Cache results
            await self._set_cached(cache_key, [p.model_dump() for p in papers])

            print(f"✅ Found {len(papers)} papers from Semantic Scholar")
            return papers

        except ConnectorError:
            raise
        except Exception as e:
            raise ConnectorError(f"Semantic Scholar search failed: {e}")

    async def get_paper_details(self, paper_id: str) -> Optional[NormalizedPaper]:
        """
        Get detailed information for a specific paper.

        Args:
            paper_id: Semantic Scholar paper ID

        Returns:
            Normalized paper or None if not found

        Raises:
            ConnectorError: On API error
        """

        fields = [
            "paperId",
            "title",
            "abstract",
            "authors",
            "year",
            "venue",
            "publicationVenue",
            "citationCount",
            "referenceCount",
            "influentialCitationCount",
            "url",
            "publicationDate",
            "externalIds",
        ]

        params = {"fields": ",".join(fields)}

        # Check cache
        cache_key = self._get_cache_key(f"details/{paper_id}", params)
        cached_data = await self._get_cached(cache_key)

        if cached_data:
            print(f"✅ Cache hit for paper details: {paper_id}")
            return NormalizedPaper(**cached_data)

        print(f"📄 Fetching paper details: {paper_id}")

        try:
            url = f"{self.BASE_URL}/paper/{paper_id}"
            response = await self._make_request(
                "GET",
                url,
                params=params,
                headers=self._get_headers(),
            )

            data = response.json()
            paper = self._normalize_paper(data)

            # Cache result
            await self._set_cached(cache_key, paper.model_dump())

            return paper

        except ConnectorError as e:
            if "404" in str(e):
                return None
            raise
        except Exception as e:
            raise ConnectorError(f"Failed to fetch paper details: {e}")
