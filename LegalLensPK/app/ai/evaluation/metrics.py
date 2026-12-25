"""Information Retrieval & Groundedness metrics (Recall@K, MRR, nDCG@K, Abstention)."""
from __future__ import annotations

import math


def recall_at_k(retrieved_section_ids: list[int], expected_section_id: int | None, k: int) -> float:
    if expected_section_id is None:
        return 0.0
    return 1.0 if expected_section_id in retrieved_section_ids[:k] else 0.0


def mean_reciprocal_rank(retrieved_section_ids: list[int], expected_section_id: int | None) -> float:
    if expected_section_id is None:
        return 0.0
    for rank, sec_id in enumerate(retrieved_section_ids, start=1):
        if sec_id == expected_section_id:
            return 1.0 / rank
    return 0.0


def ndcg_at_k(retrieved_section_ids: list[int], expected_section_id: int | None, k: int = 5) -> float:
    if expected_section_id is None:
        return 0.0
    for rank, sec_id in enumerate(retrieved_section_ids[:k], start=1):
        if sec_id == expected_section_id:
            return 1.0 / math.log2(rank + 1)
    return 0.0
