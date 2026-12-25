"""Module C — AI Knowledge, Chunks, Embeddings, Search Indexes, Retrieval Logs, and Sources."""
from __future__ import annotations

from datetime import datetime, timezone

from app.extensions import db


class LegalChunk(db.Model):
    """Section-aware retrieval chunk derived from a LegalSection."""

    __tablename__ = "legal_chunks"
    __table_args__ = (
        db.UniqueConstraint("section_id", "chunk_index", name="uq_section_chunk_index"),
    )

    id = db.Column(db.Integer, primary_key=True)
    section_id = db.Column(
        db.Integer,
        db.ForeignKey("legal_sections.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    act_id = db.Column(
        db.Integer, db.ForeignKey("legal_acts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    chunk_index = db.Column(db.Integer, nullable=False, default=0)
    chunk_text = db.Column(db.Text, nullable=False)
    token_count = db.Column(db.Integer, nullable=False, default=0)
    char_count = db.Column(db.Integer, nullable=False, default=0)
    heading_context = db.Column(db.String(300), nullable=True)
    language = db.Column(db.String(20), nullable=False, default="en")
    metadata_json = db.Column(db.Text, nullable=True)
    is_indexed = db.Column(db.Boolean, nullable=False, default=False, index=True)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    section = db.relationship("LegalSection", back_populates="chunks")
    act = db.relationship("LegalAct", back_populates="chunks")
    embedding_record = db.relationship(
        "EmbeddingRecord", back_populates="chunk", uselist=False, cascade="all, delete-orphan"
    )
    source_references = db.relationship(
        "SourceReference", back_populates="chunk", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<LegalChunk id={self.id} section={self.section_id} idx={self.chunk_index}>"


class EmbeddingRecord(db.Model):
    """Embedding metadata and vector payload for a LegalChunk."""

    __tablename__ = "embedding_records"

    id = db.Column(db.Integer, primary_key=True)
    chunk_id = db.Column(
        db.Integer,
        db.ForeignKey("legal_chunks.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    model_name = db.Column(db.String(180), nullable=False)
    dimension = db.Column(db.Integer, nullable=False, default=384)
    vector_norm = db.Column(db.Float, nullable=False, default=1.0)
    faiss_position = db.Column(db.Integer, nullable=True, index=True)
    embedding_blob = db.Column(db.LargeBinary, nullable=True)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    chunk = db.relationship("LegalChunk", back_populates="embedding_record")

    def __repr__(self) -> str:
        return f"<EmbeddingRecord chunk={self.chunk_id} dim={self.dimension}>"


class SearchIndex(db.Model):
    """Tracks BM25 and FAISS dense search index builds and health."""

    __tablename__ = "search_indexes"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False, index=True)
    index_type = db.Column(db.String(40), nullable=False)
    model_name = db.Column(db.String(180), nullable=True)
    document_count = db.Column(db.Integer, nullable=False, default=0)
    chunk_count = db.Column(db.Integer, nullable=False, default=0)
    index_path = db.Column(db.String(300), nullable=True)
    status = db.Column(db.String(32), nullable=False, default="stale", index=True)
    last_built_at = db.Column(db.DateTime(timezone=True), nullable=True)
    build_duration_ms = db.Column(db.Integer, nullable=True)
    notes = db.Column(db.String(255), nullable=True)

    def __repr__(self) -> str:
        return f"<SearchIndex {self.name} ({self.status})>"


class RetrievalLog(db.Model):
    """Logs every hybrid retrieval execution for observability and diagnostics."""

    __tablename__ = "retrieval_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    chat_message_id = db.Column(
        db.Integer,
        db.ForeignKey("chat_messages.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    raw_query = db.Column(db.Text, nullable=False)
    normalized_query = db.Column(db.Text, nullable=True)
    detected_language = db.Column(db.String(24), nullable=False, default="en")
    retrieval_mode = db.Column(db.String(40), nullable=False, default="hybrid_rerank")
    bm25_hits = db.Column(db.Integer, nullable=False, default=0)
    dense_hits = db.Column(db.Integer, nullable=False, default=0)
    final_hits = db.Column(db.Integer, nullable=False, default=0)
    top_score = db.Column(db.Float, nullable=True)
    latency_ms = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )

    user = db.relationship("User")
    chat_message = db.relationship("ChatMessage", back_populates="retrieval_logs")

    def __repr__(self) -> str:
        return f"<RetrievalLog id={self.id} lang={self.detected_language} hits={self.final_hits}>"


class SourceReference(db.Model):
    """Authoritative provenance record linking a chunk/Act to an official source URL."""

    __tablename__ = "source_references"

    id = db.Column(db.Integer, primary_key=True)
    chunk_id = db.Column(
        db.Integer, db.ForeignKey("legal_chunks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    act_id = db.Column(
        db.Integer, db.ForeignKey("legal_acts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_title = db.Column(db.String(255), nullable=False)
    source_url = db.Column(db.String(500), nullable=False)
    publisher = db.Column(db.String(180), nullable=False)
    verified_by = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    verified_at = db.Column(db.DateTime(timezone=True), nullable=True)
    reliability_tier = db.Column(db.String(40), nullable=False, default="official_primary")
    notes = db.Column(db.String(255), nullable=True)

    chunk = db.relationship("LegalChunk", back_populates="source_references")
    act = db.relationship("LegalAct", back_populates="source_references")
    verifier = db.relationship("User")

    def __repr__(self) -> str:
        return f"<SourceReference {self.source_title[:40]}>"
