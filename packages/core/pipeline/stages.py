"""Canonical pipeline stage definitions"""

# Canonical pipeline stages in strict execution order
CORE_STAGES = [
    "plan",              # Research planning
    "retrieve",          # Paper discovery
    "clean",             # Data normalization
    "embed",             # Generate embeddings
    "classify",          # Topic classification
    "rank_cluster",      # Ranking and clustering
    "summarize_report",  # Report generation
    "inquire",           # Optional Q&A
]

# Map existing functions to canonical stages
STAGE_FUNCTION_MAP = {
    "plan": "_plan_research",
    "retrieve": "discover_papers",
    "clean": None,  # Implicit in retrieve
    "embed": None,  # Implicit in rank_cluster
    "classify": "tag_papers",
    "rank_cluster": "rank_papers + cluster_papers",
    "summarize_report": None,  # Not implemented
    "inquire": None,  # Not implemented
}
