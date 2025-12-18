"""CLI search tool for testing connectors

Usage:
    python -m packages.core.cli.search --query "self driving urban" --limit 10
    python -m packages.core.cli.search --query "quantum computing" --source arxiv
    python -m packages.core.cli.search --query "machine learning" --source semantic_scholar --format table  # noqa: E501
"""

import argparse
import asyncio
import json
import sys
from typing import List

from packages.core.config import settings
from packages.core.connectors import (
    ArxivConnector,
    NormalizedPaper,
    SemanticScholarConnector,
)


def format_paper_json(papers: List[NormalizedPaper]) -> str:
    """Format papers as JSON"""
    return json.dumps(
        [p.model_dump(exclude={"raw_json"}) for p in papers],
        indent=2,
        default=str,
    )


def format_paper_table(papers: List[NormalizedPaper]) -> str:
    """Format papers as ASCII table"""
    if not papers:
        return "No papers found."

    lines = []
    lines.append("=" * 100)
    lines.append(f"Found {len(papers)} papers")
    lines.append("=" * 100)

    for i, paper in enumerate(papers, 1):
        lines.append(f"\n{i}. {paper.title}")
        lines.append(
            f"   Source: {paper.source} | Year: {paper.year or 'N/A'} | "
            f"Citations: {paper.citations}"
        )
        lines.append(f"   Authors: {', '.join(a.name for a in paper.authors[:3])}")
        if len(paper.authors) > 3:
            lines.append(f"            (+{len(paper.authors) - 3} more)")
        if paper.venue:
            lines.append(f"   Venue: {paper.venue}")
        if paper.url:
            lines.append(f"   URL: {paper.url}")
        if paper.abstract:
            abstract_preview = (
                paper.abstract[:200] + "..." if len(paper.abstract) > 200 else paper.abstract
            )
            lines.append(f"   Abstract: {abstract_preview}")

    lines.append("\n" + "=" * 100)
    return "\n".join(lines)


async def search_papers(
    query: str,
    limit: int = 10,
    source: str = "all",
    format: str = "table",
) -> str:
    """
    Search for papers using connectors.

    Args:
        query: Search query
        limit: Maximum number of results
        source: Source to search (arxiv, semantic_scholar, all)
        format: Output format (json, table)

    Returns:
        Formatted output string
    """

    all_papers = []

    # Initialize connectors
    connectors = []

    if source in ("all", "arxiv"):
        arxiv = ArxivConnector(redis_client=None)
        connectors.append(("arXiv", arxiv))

    if source in ("all", "semantic_scholar"):
        # Use API key from settings if available
        api_key = settings.semantic_scholar_api_key or None
        s2 = SemanticScholarConnector(api_key=api_key, redis_client=None)
        connectors.append(("Semantic Scholar", s2))

    try:
        # Search each connector
        for name, connector in connectors:
            print(f"\n🔍 Searching {name}...", file=sys.stderr)
            try:
                papers = await connector.search(query, max_results=limit)
                all_papers.extend(papers)
                print(f"✅ {name}: Found {len(papers)} papers", file=sys.stderr)
            except Exception as e:
                print(f"❌ {name}: Error - {e}", file=sys.stderr)
            finally:
                await connector.close()

        # Sort by citations (descending)
        all_papers.sort(key=lambda p: p.citations, reverse=True)

        # Limit total results
        all_papers = all_papers[:limit]

        # Format output
        if format == "json":
            return format_paper_json(all_papers)
        else:
            return format_paper_table(all_papers)

    finally:
        # Ensure all connectors are closed
        for _, connector in connectors:
            try:
                await connector.close()
            except Exception:  # Changed bare except
                pass


def main():
    """CLI entry point"""
    parser = argparse.ArgumentParser(
        description="Search for academic papers using Aut Scholar connectors",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s --query "self driving urban" --limit 10
  %(prog)s --query "quantum computing" --source arxiv
  %(prog)s --query "machine learning" --source semantic_scholar --format json
  %(prog)s --query "neural networks" --format table
        """,
    )

    parser.add_argument(
        "--query",
        "-q",
        required=True,
        help="Search query",
    )

    parser.add_argument(
        "--limit",
        "-l",
        type=int,
        default=10,
        help="Maximum number of results (default: 10)",
    )

    parser.add_argument(
        "--source",
        "-s",
        choices=["all", "arxiv", "semantic_scholar"],
        default="all",
        help="Source to search (default: all)",
    )

    parser.add_argument(
        "--format",
        "-f",
        choices=["json", "table"],
        default="table",
        help="Output format (default: table)",
    )

    args = parser.parse_args()

    # Run search
    print("\n🚀 Aut Scholar - Paper Search", file=sys.stderr)
    print(f"Query: {args.query}", file=sys.stderr)
    print(f"Source: {args.source}", file=sys.stderr)
    print(f"Limit: {args.limit}", file=sys.stderr)

    try:
        result = asyncio.run(
            search_papers(
                query=args.query,
                limit=args.limit,
                source=args.source,
                format=args.format,
            )
        )

        # Print formatted results to stdout
        print(result)

    except KeyboardInterrupt:
        print("\n\n⚠️  Search cancelled by user", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"\n\n❌ Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
