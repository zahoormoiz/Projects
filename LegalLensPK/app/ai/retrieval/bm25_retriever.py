"""BM25 keyword retriever over LegalChunk records using rank-bm25."""
from __future__ import annotations

import os
import pickle
import re
from dataclasses import dataclass
from pathlib import Path

from rank_bm25 import BM25Okapi

from app.models.ai_retrieval import LegalChunk
from app.models.legal_documents import LegalAct, LegalSection

TOKEN_RE = re.compile(r"[\w\u0600-\u06FF]+", re.UNICODE)


def tokenize(text: str) -> list[str]:
    return [t.lower() for t in TOKEN_RE.findall(text or "")]


@dataclass
class RetrievalCandidate:
    """Unified retrieval result candidate passed between BM25, Dense, RRF, and Reranker."""

    chunk_id: int
    section_id: int
    act_id: int
    act_title: str
    act_short_title: str
    section_number: str
    section_title: str
    heading_context: str
    chunk_text: str
    source_url: str
    jurisdiction_name: str
    bm25_score: float = 0.0
    dense_score: float = 0.0
    rrf_score: float = 0.0
    rerank_score: float = 0.0
    final_score: float = 0.0


class BM25Retriever:
    """Builds, persists, and queries a BM25Okapi index over published legal chunks."""

    def __init__(self, index_dir: str | None = None) -> None:
        self.index_dir = Path(index_dir) if index_dir else None
        self.bm25: BM25Okapi | None = None
        self.chunk_ids: list[int] = []
        self.meta_by_chunk_id: dict[int, dict] = {}

    def _index_file(self) -> Path | None:
        if not self.index_dir:
            return None
        return self.index_dir / "bm25_index.pkl"

    def build_from_db(self, persist: bool = True) -> int:
        """Build BM25 index from all published LegalChunk rows in SQLAlchemy."""
        rows = (
            LegalChunk.query.join(LegalSection, LegalChunk.section_id == LegalSection.id)
            .join(LegalAct, LegalChunk.act_id == LegalAct.id)
            .filter(LegalAct.is_published.is_(True))
            .order_by(LegalChunk.id.asc())
            .all()
        )
        tokenized_corpus: list[list[str]] = []
        self.chunk_ids = []
        self.meta_by_chunk_id = {}

        for chunk in rows:
            act = chunk.act
            section = chunk.section
            jurisdiction_name = act.jurisdiction.name if act and act.jurisdiction else "Federal"
            searchable = " ".join(
                filter(
                    None,
                    [
                        act.title if act else "",
                        act.short_title if act else "",
                        f"Section {section.section_number}" if section else "",
                        section.title if section else "",
                        chunk.heading_context or "",
                        chunk.chunk_text or "",
                        section.plain_english_summary if section else "",
                        section.urdu_summary if section else "",
                    ],
                )
            )
            tokens = tokenize(searchable)
            tokenized_corpus.append(tokens if tokens else ["empty"])
            self.chunk_ids.append(chunk.id)
            self.meta_by_chunk_id[chunk.id] = {
                "chunk_id": chunk.id,
                "section_id": chunk.section_id,
                "act_id": chunk.act_id,
                "act_title": act.title if act else "",
                "act_short_title": act.short_title if act else "",
                "section_number": section.section_number if section else "",
                "section_title": section.title if section else "",
                "heading_context": chunk.heading_context or "",
                "chunk_text": chunk.chunk_text,
                "source_url": act.source_url if act else "",
                "jurisdiction_name": jurisdiction_name,
            }

        self.bm25 = BM25Okapi(tokenized_corpus) if tokenized_corpus else None

        if persist and self.index_dir:
            self.index_dir.mkdir(parents=True, exist_ok=True)
            idx_file = self._index_file()
            if idx_file:
                with open(idx_file, "wb") as f:
                    pickle.dump(
                        {
                            "bm25": self.bm25,
                            "chunk_ids": self.chunk_ids,
                            "meta_by_chunk_id": self.meta_by_chunk_id,
                        },
                        f,
                    )
        return len(self.chunk_ids)

    def load_or_build(self) -> int:
        idx_file = self._index_file()
        if idx_file and idx_file.exists():
            try:
                with open(idx_file, "rb") as f:
                    payload = pickle.load(f)
                self.bm25 = payload["bm25"]
                self.chunk_ids = payload["chunk_ids"]
                self.meta_by_chunk_id = payload["meta_by_chunk_id"]
                return len(self.chunk_ids)
            except Exception:
                pass
        return self.build_from_db(persist=bool(self.index_dir))

    def search(self, query: str, top_k: int = 20, act_id: int | None = None) -> list[RetrievalCandidate]:
        """Return top_k BM25 RetrievalCandidate items sorted descending by BM25 score."""
        if self.bm25 is None or not self.chunk_ids:
            self.load_or_build()
        if self.bm25 is None or not self.chunk_ids:
            return []

        q_tokens = tokenize(query)
        if not q_tokens:
            return []

        scores = self.bm25.get_scores(q_tokens)
        scored_pairs = []
        for pos, score in enumerate(scores):
            if score <= 0:
                continue
            cid = self.chunk_ids[pos]
            meta = self.meta_by_chunk_id[cid]
            if act_id is not None and meta["act_id"] != act_id:
                continue
            scored_pairs.append((cid, float(score)))

        scored_pairs.sort(key=lambda x: x[1], reverse=True)
        max_score = scored_pairs[0][1] if scored_pairs else 1.0

        results: list[RetrievalCandidate] = []
        for cid, score in scored_pairs[:top_k]:
            meta = self.meta_by_chunk_id[cid]
            norm_score = score / max_score if max_score > 0 else 0.0
            results.append(
                RetrievalCandidate(
                    **meta,
                    bm25_score=score,
                    final_score=norm_score,
                )
            )
        return results
