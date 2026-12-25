"""Dense FAISS vector retriever over LegalChunk embeddings."""
from __future__ import annotations

import pickle
from pathlib import Path

import faiss
import numpy as np

from app.ai.retrieval.bm25_retriever import RetrievalCandidate
from app.ai.retrieval.embeddings import EmbeddingService
from app.extensions import db
from app.models.ai_retrieval import EmbeddingRecord, LegalChunk
from app.models.legal_documents import LegalAct, LegalSection


class DenseRetriever:
    """FAISS inner-product (cosine similarity on normalized vectors) dense retriever."""

    def __init__(
        self,
        index_dir: str | None = None,
        embedding_service: EmbeddingService | None = None,
    ) -> None:
        self.index_dir = Path(index_dir) if index_dir else None
        self.embedding_service = embedding_service or EmbeddingService()
        self.index: faiss.IndexFlatIP | None = None
        self.chunk_ids: list[int] = []
        self.meta_by_chunk_id: dict[int, dict] = {}

    def _faiss_file(self) -> Path | None:
        return self.index_dir / "legal_chunks.faiss" if self.index_dir else None

    def _meta_file(self) -> Path | None:
        return self.index_dir / "dense_meta.pkl" if self.index_dir else None

    def build_from_db(self, persist: bool = True, update_embedding_records: bool = True) -> int:
        """Compute embeddings for all published LegalChunks and populate FAISS IndexFlatIP."""
        rows = (
            LegalChunk.query.join(LegalSection, LegalChunk.section_id == LegalSection.id)
            .join(LegalAct, LegalChunk.act_id == LegalAct.id)
            .filter(LegalAct.is_published.is_(True))
            .order_by(LegalChunk.id.asc())
            .all()
        )
        self.chunk_ids = []
        self.meta_by_chunk_id = {}
        texts: list[str] = []

        for chunk in rows:
            act = chunk.act
            section = chunk.section
            jurisdiction_name = act.jurisdiction.name if act and act.jurisdiction else "Federal"
            doc_text = " | ".join(
                filter(
                    None,
                    [
                        act.title if act else "",
                        f"Section {section.section_number}: {section.title}" if section else "",
                        chunk.chunk_text,
                        section.plain_english_summary if section else "",
                        section.urdu_summary if section else "",
                    ],
                )
            )
            texts.append(doc_text)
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

        if not texts:
            self.index = None
            return 0

        vectors = self.embedding_service.encode(texts)
        dim = int(vectors.shape[1])
        index = faiss.IndexFlatIP(dim)
        index.add(vectors)
        self.index = index

        if update_embedding_records:
            for pos, chunk in enumerate(rows):
                vec = vectors[pos]
                rec = chunk.embedding_record
                if rec is None:
                    rec = EmbeddingRecord(
                        chunk_id=chunk.id,
                        model_name=self.embedding_service.active_backend,
                        dimension=dim,
                        vector_norm=float(np.linalg.norm(vec)),
                        faiss_position=pos,
                        embedding_blob=vec.tobytes(),
                    )
                    db.session.add(rec)
                else:
                    rec.model_name = self.embedding_service.active_backend
                    rec.dimension = dim
                    rec.vector_norm = float(np.linalg.norm(vec))
                    rec.faiss_position = pos
                    rec.embedding_blob = vec.tobytes()
                chunk.is_indexed = True
            db.session.commit()

        if persist and self.index_dir:
            self.index_dir.mkdir(parents=True, exist_ok=True)
            faiss_file = self._faiss_file()
            meta_file = self._meta_file()
            if faiss_file and meta_file:
                faiss.write_index(self.index, str(faiss_file))
                with open(meta_file, "wb") as f:
                    pickle.dump(
                        {
                            "chunk_ids": self.chunk_ids,
                            "meta_by_chunk_id": self.meta_by_chunk_id,
                        },
                        f,
                    )
        return len(self.chunk_ids)

    def load_or_build(self) -> int:
        faiss_file = self._faiss_file()
        meta_file = self._meta_file()
        if faiss_file and meta_file and faiss_file.exists() and meta_file.exists():
            try:
                self.index = faiss.read_index(str(faiss_file))
                with open(meta_file, "rb") as f:
                    payload = pickle.load(f)
                self.chunk_ids = payload["chunk_ids"]
                self.meta_by_chunk_id = payload["meta_by_chunk_id"]
                return len(self.chunk_ids)
            except Exception:
                pass
        return self.build_from_db(persist=bool(self.index_dir), update_embedding_records=True)

    def search(self, query: str, top_k: int = 20, act_id: int | None = None) -> list[RetrievalCandidate]:
        """Return top_k dense FAISS candidates sorted by cosine similarity."""
        if self.index is None or not self.chunk_ids:
            self.load_or_build()
        if self.index is None or not self.chunk_ids:
            return []

        q_vec = self.embedding_service.encode([query])
        if q_vec.shape[0] == 0 or q_vec.shape[1] != self.index.d:
            self.build_from_db(persist=bool(self.index_dir), update_embedding_records=False)
            if self.index is None:
                return []

        search_k = min(len(self.chunk_ids), max(top_k * 3, top_k))
        scores, indices = self.index.search(q_vec, search_k)

        results: list[RetrievalCandidate] = []
        for idx, score in zip(indices[0], scores[0]):
            if idx < 0 or idx >= len(self.chunk_ids):
                continue
            cid = self.chunk_ids[idx]
            meta = self.meta_by_chunk_id[cid]
            if act_id is not None and meta["act_id"] != act_id:
                continue
            sim = float(max(0.0, score))
            results.append(
                RetrievalCandidate(
                    **meta,
                    dense_score=sim,
                    final_score=sim,
                )
            )
            if len(results) >= top_k:
                break
        return results
