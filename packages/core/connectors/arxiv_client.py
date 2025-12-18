"""arXiv API connector"""

import xml.etree.ElementTree as ET
from datetime import datetime
from typing import List, Optional

from packages.core.connectors.base import BaseConnector, ConnectorError
from packages.core.connectors.models import Author, NormalizedPaper


class ArxivConnector(BaseConnector):
    """
    arXiv API connector.

    Docs: https://info.arxiv.org/help/api/index.html

    Features:
    - Search by query with date range filtering
    - No API key required
    - Rate limit: 3 requests per second (180/min max)
    - Returns normalized paper objects
    """

    BASE_URL = "http://export.arxiv.org/api/query"
    NAMESPACE = {"atom": "http://www.w3.org/2005/Atom"}

    def __init__(self, **kwargs):
        # arXiv recommends max 3 req/sec, so 180/min is safe
        kwargs.setdefault("rate_limit", 180)
        super().__init__(**kwargs)

    @property
    def name(self) -> str:
        return "arxiv"

    def _build_query(
        self,
        query: str,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> str:
        """Build arXiv query string with date range filtering"""

        # Base query
        search_query = f"all:{query}"

        # Add date range if provided
        # arXiv uses submittedDate in format YYYYMMDDHHMM
        if start_date or end_date:
            date_parts = []

            if start_date:
                start_str = start_date.strftime("%Y%m%d%H%M")
                date_parts.append(f"submittedDate:[{start_str} TO ")
            else:
                date_parts.append("submittedDate:[* TO ")

            if end_date:
                end_str = end_date.strftime("%Y%m%d%H%M")
                date_parts.append(f"{end_str}]")
            else:
                date_parts.append("*]")

            date_query = "".join(date_parts)
            search_query = f"{search_query} AND {date_query}"

        return search_query

    def _parse_entry(self, entry: ET.Element) -> NormalizedPaper:
        """Parse arXiv XML entry to NormalizedPaper"""

        # Helper to get text from element
        def get_text(tag: str, default: str = "") -> str:
            elem = entry.find(f"atom:{tag}", self.NAMESPACE)
            return elem.text.strip() if elem is not None and elem.text else default

        # Extract core fields
        paper_id = get_text("id").split("/abs/")[-1]  # Extract ID from URL
        title = get_text("title").replace("\n", " ").strip()
        abstract = get_text("summary").replace("\n", " ").strip()

        # Parse authors
        authors = []
        for author_elem in entry.findall("atom:author", self.NAMESPACE):
            name_elem = author_elem.find("atom:name", self.NAMESPACE)
            if name_elem is not None and name_elem.text:
                authors.append(Author(name=name_elem.text.strip()))

        # Parse dates
        published_str = get_text("published")
        updated_str = get_text("updated")

        published_date = None
        year = None
        if published_str:
            try:
                published_date = datetime.fromisoformat(published_str.replace("Z", "+00:00"))
                year = published_date.year
            except ValueError:
                pass

        updated_date = None
        if updated_str:
            try:
                updated_date = datetime.fromisoformat(updated_str.replace("Z", "+00:00"))
            except ValueError:
                pass

        # Get primary category for venue
        primary_cat = entry.find(
            "arxiv:primary_category", {"arxiv": "http://arxiv.org/schemas/atom"}
        )
        venue = "arXiv"
        if primary_cat is not None:
            term = primary_cat.get("term", "")
            venue = f"arXiv ({term})"

        # DOI (if available)
        doi = None
        for link in entry.findall("atom:link", self.NAMESPACE):
            if link.get("title") == "doi":
                doi = link.get("href", "").replace("https://doi.org/", "")
                break

        # URL (abs page)
        url = None
        for link in entry.findall("atom:link", self.NAMESPACE):
            if link.get("rel") == "alternate":
                url = link.get("href")
                break

        return NormalizedPaper(
            paper_id=paper_id,
            source="arxiv",
            title=title,
            abstract=abstract if abstract else None,
            authors=authors,
            year=year,
            venue=venue,
            doi=doi,
            url=url,
            citations=0,  # arXiv doesn't provide citation counts
            published_date=published_date,
            updated_date=updated_date,
            raw_json={"arxiv_id": paper_id},
        )

    async def search(
        self,
        query: str,
        max_results: int = 10,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        sort_by: str = "relevance",  # relevance, lastUpdatedDate, submittedDate
        **kwargs,
    ) -> List[NormalizedPaper]:
        """
        Search arXiv for papers.

        Args:
            query: Search query (searches all fields)
            max_results: Maximum number of results (default: 10)
            start_date: Filter papers after this date
            end_date: Filter papers before this date
            sort_by: Sort order (relevance, lastUpdatedDate, submittedDate)

        Returns:
            List of normalized papers

        Raises:
            ConnectorError: On API error
        """

        # Build query
        search_query = self._build_query(query, start_date, end_date)

        # Build parameters
        params = {
            "search_query": search_query,
            "start": 0,
            "max_results": max_results,
            "sortBy": sort_by,
            "sortOrder": "descending",
        }

        # Check cache
        cache_key = self._get_cache_key("search", params)
        cached_data = await self._get_cached(cache_key)

        if cached_data:
            print(f"✅ Cache hit for arXiv query: {query}")
            return [NormalizedPaper(**paper) for paper in cached_data]

        # Make request
        print(f"🔍 Searching arXiv: {query}")

        try:
            response = await self._make_request("GET", self.BASE_URL, params=params)

            # Parse XML response
            root = ET.fromstring(response.text)

            # Extract entries
            papers = []
            for entry in root.findall("atom:entry", self.NAMESPACE):
                try:
                    paper = self._parse_entry(entry)
                    papers.append(paper)
                except Exception as e:
                    print(f"⚠️  Failed to parse arXiv entry: {e}")
                    continue

            # Cache results
            await self._set_cached(cache_key, [p.model_dump() for p in papers])

            print(f"✅ Found {len(papers)} papers from arXiv")
            return papers

        except Exception as e:
            raise ConnectorError(f"arXiv search failed: {e}")
