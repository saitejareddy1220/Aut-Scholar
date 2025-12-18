"""Clustering stage: group papers and generate summaries"""

import logging
from datetime import datetime
from typing import Dict, List

import numpy as np
from sklearn.cluster import DBSCAN, KMeans

try:
    import hdbscan

    HAS_HDBSCAN = True
except ImportError:
    HAS_HDBSCAN = False

from packages.core.pipeline.base import PipelineContext, PipelineError, PipelineStage
from packages.core.pipeline.tag import TaggedPaper
from packages.core.providers import BaseProvider

logger = logging.getLogger(__name__)


class PaperCluster:
    """A cluster of related papers"""

    def __init__(
        self,
        cluster_id: int,
        papers: List[TaggedPaper],
        centroid: List[float] = None,
        summary: str = "",
    ):
        self.cluster_id = cluster_id
        self.papers = papers
        self.centroid = centroid
        self.summary = summary

    @property
    def size(self) -> int:
        return len(self.papers)

    @property
    def avg_score(self) -> float:
        if not self.papers:
            return 0.0
        return np.mean([p.ranked_paper.final_score for p in self.papers])


async def cluster_papers(
    context: PipelineContext,
    tagged_papers: List[TaggedPaper],
    paper_embeddings: Dict[str, List[float]],
    provider: BaseProvider,
    method: str = "kmeans",
    n_clusters: int = 5,
    min_cluster_size: int = 3,
) -> List[PaperCluster]:
    """
    Cluster papers using embeddings and generate cluster summaries.

    Args:
        context: Pipeline context
        tagged_papers: List of tagged papers
        paper_embeddings: Dict of paper_id -> embedding
        provider: Model provider for summarization
        method: Clustering method (kmeans, dbscan, hdbscan)
        n_clusters: Number of clusters for kmeans
        min_cluster_size: Minimum cluster size for HDBSCAN

    Returns:
        List of PaperCluster objects

    Raises:
        PipelineError: On clustering failure
    """

    context.set_stage(PipelineStage.RANK_CLUSTER)
    stage_start = datetime.utcnow()

    try:
        # Build embedding matrix
        embeddings_list = []
        valid_papers = []

        for tagged_paper in tagged_papers:
            paper_id = tagged_paper.ranked_paper.paper.paper_id
            embedding = paper_embeddings.get(paper_id)

            if embedding:
                embeddings_list.append(embedding)
                valid_papers.append(tagged_paper)

        if len(valid_papers) < 2:
            logger.warning(
                f"[Run {context.run_id}] Not enough papers with embeddings for clustering"
            )
            return []

        X = np.array(embeddings_list)

        # Perform clustering
        if method == "kmeans":
            labels = _cluster_kmeans(X, n_clusters)
        elif method == "dbscan":
            labels = _cluster_dbscan(X)
        elif method == "hdbscan":
            labels = _cluster_hdbscan(X, min_cluster_size)
        else:
            raise ValueError(f"Unknown clustering method: {method}")

        # Group papers by cluster
        clusters_dict: Dict[int, List[TaggedPaper]] = {}
        for paper, label in zip(valid_papers, labels):
            if label == -1:  # Noise point
                continue
            if label not in clusters_dict:
                clusters_dict[label] = []
            clusters_dict[label].append(paper)

        # Create PaperCluster objects
        clusters = []
        for cluster_id, papers in clusters_dict.items():
            # Compute centroid
            paper_ids = [p.ranked_paper.paper.paper_id for p in papers]
            cluster_embeddings = [
                paper_embeddings[pid] for pid in paper_ids if pid in paper_embeddings
            ]
            centroid = np.mean(cluster_embeddings, axis=0).tolist() if cluster_embeddings else None

            # Generate summary
            summary = await _generate_cluster_summary(papers, provider)

            cluster = PaperCluster(
                cluster_id=cluster_id,
                papers=papers,
                centroid=centroid,
                summary=summary,
            )
            clusters.append(cluster)

        # Sort by size (descending)
        clusters.sort(key=lambda c: c.size, reverse=True)

        # Record metrics
        duration = (datetime.utcnow() - stage_start).total_seconds()
        context.add_metric("cluster", "num_clusters", len(clusters), "clusters")
        context.add_metric("cluster", "papers_clustered", len(valid_papers), "papers")
        context.add_metric(
            "cluster",
            "avg_cluster_size",
            np.mean([c.size for c in clusters]) if clusters else 0,
            "papers",
        )
        context.add_metric("cluster", "duration", duration, "seconds")

        for i, cluster in enumerate(clusters):
            context.add_metric("cluster", f"cluster_{i}_size", cluster.size, "papers")

        logger.info(
            f"[Run {context.run_id}] Created {len(clusters)} clusters "
            f"from {len(valid_papers)} papers"
        )

        context.clusters = clusters
        return clusters

    except Exception as e:
        logger.error(f"[Run {context.run_id}] Clustering failed: {e}")
        raise PipelineError(f"Clustering failed: {e}", stage=PipelineStage.RANK_CLUSTER)


def _cluster_kmeans(X: np.ndarray, n_clusters: int) -> np.ndarray:
    """KMeans clustering"""
    n_clusters = min(n_clusters, len(X))  # Can't have more clusters than samples
    kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
    return kmeans.fit_predict(X)


def _cluster_dbscan(X: np.ndarray, eps: float = 0.5, min_samples: int = 3) -> np.ndarray:
    """DBSCAN clustering"""
    dbscan = DBSCAN(eps=eps, min_samples=min_samples, metric="cosine")
    return dbscan.fit_predict(X)


def _cluster_hdbscan(X: np.ndarray, min_cluster_size: int = 3) -> np.ndarray:
    """HDBSCAN clustering"""
    if not HAS_HDBSCAN:
        logger.warning("HDBSCAN not available, falling back to DBSCAN")
        return _cluster_dbscan(X)

    clusterer = hdbscan.HDBSCAN(min_cluster_size=min_cluster_size, metric="euclidean")
    return clusterer.fit_predict(X)


async def _generate_cluster_summary(
    papers: List[TaggedPaper],
    provider: BaseProvider,
) -> str:
    """Generate a summary of papers in cluster"""

    # Collect titles
    titles = [p.ranked_paper.paper.title for p in papers[:10]]  # Limit to top 10
    titles_text = "\n- ".join(titles)

    # Create summary text
    text = f"Papers in this cluster:\n- {titles_text}"

    try:
        summary = await provider.summarize(text, max_length=100)
        return summary
    except Exception as e:
        logger.warning(f"Failed to generate cluster summary: {e}")
        return f"Cluster of {len(papers)} papers on related topics"
