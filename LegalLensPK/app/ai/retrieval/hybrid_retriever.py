"""Hybrid Retrieval combining BM25 and Dense FAISS via Reciprocal Rank Fusion (RRF)."""
from __future__ import annotations

import time
from dataclasses import dataclass

from flask import current_app

from app.ai.reranking.cross_encoder import CrossEncoderReranker
from app.ai.retrieval.bm25_retriever import BM25Retriever, RetrievalCandidate
from app.ai.retrieval.dense_retriever import DenseRetriever
from app.ai.retrieval.query_processor import ProcessedQuery, process_query


@dataclass
class HybridRetrievalOutput:
    """Structured output returned by the hybrid retrieval & reranking pipeline."""

    processed_query: ProcessedQuery
    candidates: list[RetrievalCandidate]
    bm25_count: int
    dense_count: int
    latency_ms: int
    mode: str


def reciprocal_rank_fusion(
    bm25_results: list[RetrievalCandidate],
    dense_results: list[RetrievalCandidate],
    k: int = 60,
) -> list[RetrievalCandidate]:
    """Merge BM25 and Dense ranked lists using Reciprocal Rank Fusion (RRF)."""
    merged: dict[int, RetrievalCandidate] = {}

    for rank, cand in enumerate(bm25_results, start=1):
        entry = merged.get(cand.chunk_id)
        if entry is None:
            entry = RetrievalCandidate(
                chunk_id=cand.chunk_id,
                section_id=cand.section_id,
                act_id=cand.act_id,
                act_title=cand.act_title,
                act_short_title=cand.act_short_title,
                section_number=cand.section_number,
                section_title=cand.section_title,
                heading_context=cand.heading_context,
                chunk_text=cand.chunk_text,
                source_url=cand.source_url,
                jurisdiction_name=cand.jurisdiction_name,
                bm25_score=cand.bm25_score,
            )
            merged[cand.chunk_id] = entry
        else:
            entry.bm25_score = max(entry.bm25_score, cand.bm25_score)
        entry.rrf_score += 1.0 / (k + rank)

    for rank, cand in enumerate(dense_results, start=1):
        entry = merged.get(cand.chunk_id)
        if entry is None:
            entry = RetrievalCandidate(
                chunk_id=cand.chunk_id,
                section_id=cand.section_id,
                act_id=cand.act_id,
                act_title=cand.act_title,
                act_short_title=cand.act_short_title,
                section_number=cand.section_number,
                section_title=cand.section_title,
                heading_context=cand.heading_context,
                chunk_text=cand.chunk_text,
                source_url=cand.source_url,
                jurisdiction_name=cand.jurisdiction_name,
                dense_score=cand.dense_score,
            )
            merged[cand.chunk_id] = entry
        else:
            entry.dense_score = max(entry.dense_score, cand.dense_score)
        entry.rrf_score += 1.0 / (k + rank)

    fused = list(merged.values())
    for item in fused:
        item.final_score = item.rrf_score
    fused.sort(key=lambda c: c.rrf_score, reverse=True)
    return fused


class HybridRetriever:
    """Orchestrates query processing, BM25, Dense FAISS, RRF, and Cross-Encoder reranking."""

    def __init__(
        self,
        index_dir: str | None = None,
        bm25_retriever: BM25Retriever | None = None,
        dense_retriever: DenseRetriever | None = None,
        reranker: CrossEncoderReranker | None = None,
    ) -> None:
        if index_dir is None:
            try:
                index_dir = current_app.config.get("INDEX_FOLDER")
            except RuntimeError:
                index_dir = None
        self.index_dir = index_dir
        self.bm25 = bm25_retriever or BM25Retriever(index_dir=index_dir)
        self.dense = dense_retriever or DenseRetriever(index_dir=index_dir)
        self.reranker = reranker or CrossEncoderReranker()

    def rebuild_indexes(self) -> dict[str, int]:
        bm25_count = self.bm25.build_from_db(persist=bool(self.index_dir))
        dense_count = self.dense.build_from_db(
            persist=bool(self.index_dir), update_embedding_records=True
        )
        return {"bm25_chunks": bm25_count, "dense_chunks": dense_count}

    def retrieve(
        self,
        query: str,
        mode: str = "hybrid_rerank",
        language_override: str | None = None,
        act_id: int | None = None,
        bm25_top_k: int | None = None,
        dense_top_k: int | None = None,
        final_top_k: int | None = None,
    ) -> HybridRetrievalOutput:
        start = time.perf_counter()
        try:
            bm25_k = bm25_top_k or int(current_app.config.get("BM25_TOP_K", 20))
            dense_k = dense_top_k or int(current_app.config.get("DENSE_TOP_K", 20))
            rerank_k = final_top_k or int(current_app.config.get("RERANK_TOP_K", 6))
        except RuntimeError:
            bm25_k = bm25_top_k or 20
            dense_k = dense_top_k or 20
            rerank_k = final_top_k or 6

        pq = process_query(query, language_override=language_override)
        effective_query = pq.normalized_query or pq.cleaned_query

        bm25_hits: list[RetrievalCandidate] = []
        dense_hits: list[RetrievalCandidate] = []

        if mode in {"bm25", "bm25_only", "hybrid", "hybrid_rrf", "hybrid_rerank"}:
            bm25_hits = self.bm25.search(effective_query, top_k=bm25_k, act_id=act_id)

        if mode in {"dense", "dense_only", "hybrid", "hybrid_rrf", "hybrid_rerank"}:
            dense_hits = self.dense.search(effective_query, top_k=dense_k, act_id=act_id)

        if mode in {"bm25", "bm25_only"}:
            candidates = bm25_hits[:rerank_k]
        elif mode in {"dense", "dense_only"}:
            candidates = dense_hits[:rerank_k]
        elif mode in {"hybrid", "hybrid_rrf"}:
            candidates = reciprocal_rank_fusion(bm25_hits, dense_hits)[:rerank_k]
        else:
            fused = reciprocal_rank_fusion(bm25_hits, dense_hits)
            candidates = self.reranker.rerank(
                effective_query,
                fused,
                top_k=rerank_k,
                section_hints=pq.section_hints,
            )

        elapsed_ms = int((time.perf_counter() - start) * 1000)
        return HybridRetrievalOutput(
            processed_query=pq,
            candidates=candidates,
            bm25_count=len(bm25_hits),
            dense_count=len(dense_hits),
            latency_ms=elapsed_ms,
            mode=mode,
        )
