"""Ranking evaluation metrics: MRR@10 and nDCG@10"""

from typing import Dict, List

import numpy as np


def mean_reciprocal_rank(relevant_ids: List[str], ranked_ids: List[str], k: int = 10) -> float:
    """
    Compute Mean Reciprocal Rank at k.

    Args:
        relevant_ids: List of relevant paper IDs
        ranked_ids: List of ranked paper IDs (from ranking system)
        k: Cutoff position (default: 10)

    Returns:
        MRR score (0-1)
    """
    ranked_ids = ranked_ids[:k]

    for i, paper_id in enumerate(ranked_ids, 1):
        if paper_id in relevant_ids:
            return 1.0 / i

    return 0.0


def ndcg_at_k(relevant_ids: List[str], ranked_ids: List[str], k: int = 10) -> float:
    """
    Compute Normalized Discounted Cumulative Gain at k.

    Args:
        relevant_ids: List of relevant paper IDs
        ranked_ids: List of ranked paper IDs
        k: Cutoff position (default: 10)

    Returns:
        nDCG score (0-1)
    """
    ranked_ids = ranked_ids[:k]

    # DCG: sum of (relevance / log2(position + 1))
    dcg = 0.0
    for i, paper_id in enumerate(ranked_ids, 1):
        if paper_id in relevant_ids:
            dcg += 1.0 / np.log2(i + 1)

    # IDCG: ideal DCG (all relevant items at top)
    idcg = 0.0
    for i in range(min(len(relevant_ids), k)):
        idcg += 1.0 / np.log2(i + 2)

    if idcg == 0:
        return 0.0

    return dcg / idcg


def evaluate_ranking(test_cases: List[Dict], ranking_func) -> Dict[str, float]:
    """
    Evaluate ranking function on test cases.

    Args:
        test_cases: List of {"query": str, "relevant_ids": List[str]}
        ranking_func: Function that takes query and returns ranked paper IDs

    Returns:
        Dict with MRR@10 and nDCG@10 scores
    """
    mrr_scores = []
    ndcg_scores = []

    for test_case in test_cases:
        query = test_case["query"]
        relevant_ids = test_case["relevant_ids"]

        # Get rankings from function
        try:
            ranked_ids = ranking_func(query)
        except Exception as e:
            print(f"Error ranking '{query}': {e}")
            continue

        # Compute metrics
        mrr = mean_reciprocal_rank(relevant_ids, ranked_ids, k=10)
        ndcg = ndcg_at_k(relevant_ids, ranked_ids, k=10)

        mrr_scores.append(mrr)
        ndcg_scores.append(ndcg)

    return {
        "mrr@10": round(np.mean(mrr_scores), 4) if mrr_scores else 0.0,
        "ndcg@10": round(np.mean(ndcg_scores), 4) if ndcg_scores else 0.0,
        "num_queries": len(mrr_scores),
    }
