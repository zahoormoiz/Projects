"""Module F — Uploaded Documents, Processing Jobs, Extracted Text, Summaries, and Access Logs."""
from __future__ import annotations

from datetime import datetime, timezone

from app.extensions import db


class UploadedDocument(db.Model):
    """User-uploaded legal PDF stored privately for extraction, summary, and Q&A."""

    __tablename__ = "uploaded_documents"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.String(500), nullable=True)
    original_filename = db.Column(db.String(255), nullable=False)
    stored_filename = db.Column(db.String(255), nullable=False, unique=True)
    storage_path = db.Column(db.String(500), nullable=False)
    mime_type = db.Column(db.String(100), nullable=False, default="application/pdf")
    file_size_bytes = db.Column(db.Integer, nullable=False)
    sha256_hash = db.Column(db.String(64), nullable=False, index=True)
    page_count = db.Column(db.Integer, nullable=False, default=0)
    processing_status = db.Column(db.String(32), nullable=False, default="queued", index=True)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    user = db.relationship("User", back_populates="uploaded_documents")
    processing_jobs = db.relationship(
        "ProcessingJob", back_populates="uploaded_document", cascade="all, delete-orphan"
    )
    extracted_pages = db.relationship(
        "ExtractedDocumentText",
        back_populates="uploaded_document",
        cascade="all, delete-orphan",
        order_by="ExtractedDocumentText.page_number.asc()",
    )
    summaries = db.relationship(
        "DocumentSummary",
        back_populates="uploaded_document",
        cascade="all, delete-orphan",
        order_by="DocumentSummary.created_at.desc()",
    )
    access_logs = db.relationship(
        "DocumentAccessLog", back_populates="uploaded_document", cascade="all, delete-orphan"
    )

    @property
    def latest_summary(self) -> DocumentSummary | None:
        return self.summaries[0] if self.summaries else None

    def __repr__(self) -> str:
        return f"<UploadedDocument {self.title[:35]} ({self.processing_status})>"


class ProcessingJob(db.Model):
    """Background or synchronous processing step for an UploadedDocument."""

    __tablename__ = "processing_jobs"

    id = db.Column(db.Integer, primary_key=True)
    uploaded_document_id = db.Column(
        db.Integer,
        db.ForeignKey("uploaded_documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    job_type = db.Column(db.String(40), nullable=False, default="extract_text")
    status = db.Column(db.String(32), nullable=False, default="queued", index=True)
    started_at = db.Column(db.DateTime(timezone=True), nullable=True)
    completed_at = db.Column(db.DateTime(timezone=True), nullable=True)
    error_message = db.Column(db.Text, nullable=True)
    metrics_json = db.Column(db.Text, nullable=True)

    uploaded_document = db.relationship("UploadedDocument", back_populates="processing_jobs")

    def __repr__(self) -> str:
        return f"<ProcessingJob doc={self.uploaded_document_id} {self.job_type}:{self.status}>"


class ExtractedDocumentText(db.Model):
    """Per-page extracted text from an UploadedDocument."""

    __tablename__ = "extracted_document_texts"
    __table_args__ = (
        db.UniqueConstraint("uploaded_document_id", "page_number", name="uq_doc_page_number"),
    )

    id = db.Column(db.Integer, primary_key=True)
    uploaded_document_id = db.Column(
        db.Integer,
        db.ForeignKey("uploaded_documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    page_number = db.Column(db.Integer, nullable=False)
    extraction_method = db.Column(db.String(32), nullable=False, default="pymupdf")
    raw_text = db.Column(db.Text, nullable=False)
    cleaned_text = db.Column(db.Text, nullable=False)
    char_count = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    uploaded_document = db.relationship("UploadedDocument", back_populates="extracted_pages")

    def __repr__(self) -> str:
        return f"<ExtractedDocumentText doc={self.uploaded_document_id} p.{self.page_number}>"


class DocumentSummary(db.Model):
    """Generated summary and key legal points for an UploadedDocument."""

    __tablename__ = "document_summaries"

    id = db.Column(db.Integer, primary_key=True)
    uploaded_document_id = db.Column(
        db.Integer,
        db.ForeignKey("uploaded_documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    model_name = db.Column(db.String(100), nullable=False)
    executive_summary = db.Column(db.Text, nullable=False)
    key_clauses_json = db.Column(db.Text, nullable=True)
    legal_risks_or_notes = db.Column(db.Text, nullable=True)
    is_ai_generated = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    uploaded_document = db.relationship("UploadedDocument", back_populates="summaries")

    def __repr__(self) -> str:
        return f"<DocumentSummary doc={self.uploaded_document_id} model={self.model_name}>"


class DocumentAccessLog(db.Model):
    """Audit trail for private document uploads, views, Q&A queries, and deletions."""

    __tablename__ = "document_access_logs"

    id = db.Column(db.Integer, primary_key=True)
    uploaded_document_id = db.Column(
        db.Integer,
        db.ForeignKey("uploaded_documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    action = db.Column(db.String(40), nullable=False, index=True)
    ip_address = db.Column(db.String(64), nullable=True)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    uploaded_document = db.relationship("UploadedDocument", back_populates="access_logs")
    user = db.relationship("User")

    def __repr__(self) -> str:
        return f"<DocumentAccessLog doc={self.uploaded_document_id} {self.action}>"
