"""Ranking evaluation script

Usage:
    python -m packages.core.eval.rank_eval
"""

import asyncio
from typing import List

from packages.core.connectors import ArxivConnector
from packages.core.eval.metrics import evaluate_ranking
from packages.core.eval.test_set import LABELED_TEST_SET

# =============== Ranking Functions ===============


async def keyword_ranking(query: str) -> List[str]:
    """Baseline: Simple keyword-based ranking using arXiv search"""
    async with ArxivConnector() as arxiv:
        papers = await arxiv.search(query, max_results=20)
        return [p.paper_id for p in papers]


async def embedding_ranking(query: str) -> List[str]:
    """Embedding-based ranking (placeholder for now)"""
    # TODO: Implement actual embedding-based ranking
    # For now, same as keyword to demonstrate eval framework
    return await keyword_ranking(query)


# =============== Evaluation ===============


async def main():
    """Run ranking evaluation"""

    print("=" * 80)
    print("Ranking Evaluation: MRR@10 and nDCG@10")
    print("=" * 80)
    print()

    print(f"Test Set: {len(LABELED_TEST_SET)} labeled queries\n")

    # Evaluate keyword ranking
    print("Evaluating Keyword Baseline...")

    def keyword_sync(query: str) -> List[str]:
        return asyncio.run(keyword_ranking(query))

    keyword_results = evaluate_ranking(LABELED_TEST_SET, keyword_sync)

    print(f"  MRR@10:  {keyword_results['mrr@10']:.4f}")
    print(f"  nDCG@10: {keyword_results['ndcg@10']:.4f}")
    print(f"  Queries: {keyword_results['num_queries']}\n")

    # Evaluate embedding ranking
    print("Evaluating Embedding Ranking...")

    def embedding_sync(query: str) -> List[str]:
        return asyncio.run(embedding_ranking(query))

    embedding_results = evaluate_ranking(LABELED_TEST_SET, embedding_sync)

    print(f"  MRR@10:  {embedding_results['mrr@10']:.4f}")
    print(f"  nDCG@10: {embedding_results['ndcg@10']:.4f}")
    print(f"  Queries: {embedding_results['num_queries']}\n")

    # Compare
    print("=" * 80)
    print("Comparison")
    print("=" * 80)
    print("                    Keyword    Embedding   Improvement")
    mrr_improvement = (
        (embedding_results["mrr@10"] - keyword_results["mrr@10"])
        / max(keyword_results["mrr@10"], 0.0001)
        * 100
    )
    ndcg_improvement = (
        (embedding_results["ndcg@10"] - keyword_results["ndcg@10"])
        / max(keyword_results["ndcg@10"], 0.0001)
        * 100
    )
    print(
        f"MRR@10             {keyword_results['mrr@10']:.4f}     "
        f"{embedding_results['mrr@10']:.4f}      {mrr_improvement:+.1f}%"
    )
    print(
        f"nDCG@10            {keyword_results['ndcg@10']:.4f}     "
        f"{embedding_results['ndcg@10']:.4f}      {ndcg_improvement:+.1f}%"
    )
    print()

    print("=" * 80)
    print("Notes:")
    print("- MRR@10: Mean Reciprocal Rank at position 10 (higher is better)")
    print("- nDCG@10: Normalized Discounted Cumulative Gain at 10 (higher is better)")
    print("- Embedding ranking uses semantic similarity (TODO: implement actual embeddings)")
    print("=" * 80)


if __name__ == "__main__":
    asyncio.run(main())
