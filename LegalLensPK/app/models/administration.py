"""Module H — Administration, Audit Logs, System Settings, Ingestion Logs, and Evaluation."""
from __future__ import annotations

from datetime import datetime, timezone

from app.extensions import db


class AuditLog(db.Model):
    """Immutable administrative and security action log."""

    __tablename__ = "audit_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    action = db.Column(db.String(80), nullable=False, index=True)
    entity_type = db.Column(db.String(64), nullable=False, index=True)
    entity_id = db.Column(db.String(64), nullable=True)
    details_json = db.Column(db.Text, nullable=True)
    ip_address = db.Column(db.String(64), nullable=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )

    user = db.relationship("User", back_populates="audit_logs")

    def __repr__(self) -> str:
        return f"<AuditLog {self.action} {self.entity_type}:{self.entity_id}>"


class SystemSetting(db.Model):
    """Runtime-configurable application and AI pipeline parameters."""

    __tablename__ = "system_settings"

    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(100), unique=True, nullable=False, index=True)
    value = db.Column(db.Text, nullable=False)
    value_type = db.Column(db.String(24), nullable=False, default="string")
    category = db.Column(db.String(60), nullable=False, default="general", index=True)
    description = db.Column(db.String(255), nullable=True)
    is_public = db.Column(db.Boolean, nullable=False, default=False)
    updated_by = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    updater = db.relationship("User")

    def __repr__(self) -> str:
        return f"<SystemSetting {self.key}={self.value}>"


class IngestionLog(db.Model):
    """Records every legal document ingestion or re-chunking job."""

    __tablename__ = "ingestion_logs"

    id = db.Column(db.Integer, primary_key=True)
    act_id = db.Column(
        db.Integer, db.ForeignKey("legal_acts.id", ondelete="SET NULL"), nullable=True, index=True
    )
    initiated_by = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    source_name = db.Column(db.String(255), nullable=False)
    source_type = db.Column(db.String(64), nullable=False, default="structured_seed")
    status = db.Column(db.String(32), nullable=False, default="started", index=True)
    sections_extracted = db.Column(db.Integer, nullable=False, default=0)
    chunks_created = db.Column(db.Integer, nullable=False, default=0)
    duration_ms = db.Column(db.Integer, nullable=False, default=0)
    error_message = db.Column(db.Text, nullable=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )

    act = db.relationship("LegalAct", back_populates="ingestion_logs")
    initiator = db.relationship("User")

    def __repr__(self) -> str:
        return f"<IngestionLog {self.source_name} ({self.status})>"


class EvaluationQuestion(db.Model):
    """Gold-standard benchmark question for evaluating retrieval and RAG quality."""

    __tablename__ = "evaluation_questions"

    id = db.Column(db.Integer, primary_key=True)
    question_text = db.Column(db.Text, nullable=False)
    language = db.Column(db.String(24), nullable=False, default="en", index=True)
    question_type = db.Column(db.String(40), nullable=False, default="semantic", index=True)
    expected_act_id = db.Column(
        db.Integer, db.ForeignKey("legal_acts.id", ondelete="SET NULL"), nullable=True, index=True
    )
    expected_section_id = db.Column(
        db.Integer, db.ForeignKey("legal_sections.id", ondelete="SET NULL"), nullable=True, index=True
    )
    expected_act_title = db.Column(db.String(255), nullable=True)
    expected_section_number = db.Column(db.String(64), nullable=True)
    expected_evidence = db.Column(db.Text, nullable=True)
    is_answerable = db.Column(db.Boolean, nullable=False, default=True, index=True)
    difficulty = db.Column(db.String(24), nullable=False, default="medium")
    reviewer_status = db.Column(db.String(32), nullable=False, default="pending", index=True)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    expected_act = db.relationship("LegalAct")
    expected_section = db.relationship("LegalSection")
    results = db.relationship(
        "EvaluationResult", back_populates="question", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<EvaluationQuestion {self.id} ({self.language}/{self.question_type})>"


class EvaluationResult(db.Model):
    """Measured retrieval & groundedness metrics for an EvaluationQuestion under an experiment."""

    __tablename__ = "evaluation_results"

    id = db.Column(db.Integer, primary_key=True)
    question_id = db.Column(
        db.Integer,
        db.ForeignKey("evaluation_questions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    experiment_name = db.Column(db.String(64), nullable=False, index=True)
    run_batch_id = db.Column(db.String(64), nullable=False, index=True)
    recall_at_5 = db.Column(db.Float, nullable=False, default=0.0)
    recall_at_10 = db.Column(db.Float, nullable=False, default=0.0)
    mrr = db.Column(db.Float, nullable=False, default=0.0)
    ndcg_at_5 = db.Column(db.Float, nullable=False, default=0.0)
    citation_accuracy = db.Column(db.Float, nullable=True)
    groundedness_score = db.Column(db.Float, nullable=True)
    abstention_correct = db.Column(db.Boolean, nullable=True)
    latency_ms = db.Column(db.Integer, nullable=False, default=0)
    retrieved_sections_json = db.Column(db.Text, nullable=True)
    reviewer_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reviewer_notes = db.Column(db.Text, nullable=True)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    question = db.relationship("EvaluationQuestion", back_populates="results")
    reviewer = db.relationship("User", foreign_keys=[reviewer_id], back_populates="evaluation_reviews")

    def __repr__(self) -> str:
        return f"<EvaluationResult q={self.question_id} exp={self.experiment_name}>"
