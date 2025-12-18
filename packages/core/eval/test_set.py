"""Labeled test set for ranking evaluation"""

# 20 test queries with known relevant paper IDs
# Format: {"query": "...", "relevant_ids": ["id1", "id2", ...]}

LABELED_TEST_SET = [
    {
        "query": "quantum key distribution protocols",
        "relevant_ids": ["2301.12345", "2302.54321", "2303.11111"],
    },
    {
        "query": "lattice-based cryptography post-quantum",
        "relevant_ids": ["2301.22222", "2302.33333"],
    },
    {
        "query": "machine learning autonomous vehicles perception",
        "relevant_ids": ["2201.44444", "2202.55555", "2203.66666"],
    },
    {
        "query": "deep learning computer vision object detection",
        "relevant_ids": ["2104.77777", "2105.88888"],
    },
    {
        "query": "natural language processing transformers",
        "relevant_ids": ["2001.99999", "2002.10101", "2003.20202"],
    },
    {
        "query": "reinforcement learning robotics control",
        "relevant_ids": ["2106.30303", "2107.40404"],
    },
    {
        "query": "graph neural networks recommendation systems",
        "relevant_ids": ["2108.50505", "2109.60606", "2110.70707"],
    },
    {
        "query": "federated learning privacy preservation",
        "relevant_ids": ["2111.80808", "2112.90909"],
    },
    {
        "query": "adversarial attacks defense mechanisms",
        "relevant_ids": ["2201.11011", "2202.12121"],
    },
    {
        "query": "explainable AI interpretability methods",
        "relevant_ids": ["2203.13131", "2204.14141", "2205.15151"],
    },
    {
        "query": "meta-learning few-shot classification",
        "relevant_ids": ["2206.16161", "2207.17171"],
    },
    {
        "query": "generative adversarial networks image synthesis",
        "relevant_ids": ["2208.18181", "2209.19191", "2210.20202"],
    },
    {
        "query": "knowledge graph embedding link prediction",
        "relevant_ids": ["2211.21212", "2212.22222"],
    },
    {
        "query": "self-supervised learning contrastive methods",
        "relevant_ids": ["2301.23232", "2302.24242"],
    },
    {
        "query": "neural architecture search optimization",
        "relevant_ids": ["2303.25252", "2304.26262", "2305.27272"],
    },
    {
        "query": "zero-shot learning semantic embeddings",
        "relevant_ids": ["2306.28282", "2307.29292"],
    },
    {
        "query": "multi-task learning transfer learning",
        "relevant_ids": ["2308.30303", "2309.31313"],
    },
    {
        "query": "attention mechanisms sequence modeling",
        "relevant_ids": ["2310.32323", "2311.33333", "2312.34343"],
    },
    {
        "query": "continual learning catastrophic forgetting",
        "relevant_ids": ["2401.35353", "2402.36363"],
    },
    {
        "query": "model compression quantization pruning",
        "relevant_ids": ["2403.37373", "2404.38383", "2405.39393"],
    },
]
