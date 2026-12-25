"""Module D — AI Legal Chat Sessions, Messages, Responses, Citations, and Feedback."""
from __future__ import annotations

from datetime import datetime, timezone

from app.extensions import db


class ChatSession(db.Model):
    """User's legal research conversation thread."""

    __tablename__ = "chat_sessions"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title = db.Column(db.String(200), nullable=False, default="New Legal Research Chat")
    language_preference = db.Column(db.String(20), nullable=False, default="auto")
    is_archived = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    user = db.relationship("User", back_populates="chat_sessions")
    messages = db.relationship(
        "ChatMessage",
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="ChatMessage.created_at.asc()",
    )

    def __repr__(self) -> str:
        return f"<ChatSession {self.id}: {self.title[:30]}>"


class ChatMessage(db.Model):
    """Individual user prompt or assistant reply inside a ChatSession."""

    __tablename__ = "chat_messages"

    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(
        db.Integer,
        db.ForeignKey("chat_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role = db.Column(db.String(20), nullable=False, index=True)
    content = db.Column(db.Text, nullable=False)
    detected_language = db.Column(db.String(24), nullable=False, default="en")
    normalized_content = db.Column(db.Text, nullable=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )

    session = db.relationship("ChatSession", back_populates="messages")
    ai_response = db.relationship(
        "AIResponse", back_populates="message", uselist=False, cascade="all, delete-orphan"
    )
    retrieval_logs = db.relationship("RetrievalLog", back_populates="chat_message")

    def __repr__(self) -> str:
        return f"<ChatMessage {self.id} ({self.role})>"


class AIResponse(db.Model):
    """Structured AI answer payload tied to an assistant ChatMessage."""

    __tablename__ = "ai_responses"

    id = db.Column(db.Integer, primary_key=True)
    message_id = db.Column(
        db.Integer,
        db.ForeignKey("chat_messages.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    model_name = db.Column(db.String(100), nullable=False)
    answer_text = db.Column(db.Text, nullable=False)
    plain_explanation = db.Column(db.Text, nullable=True)
    legal_basis_summary = db.Column(db.Text, nullable=True)
    confidence_label = db.Column(db.String(32), nullable=False, default="medium")
    is_insufficient_evidence = db.Column(db.Boolean, nullable=False, default=False)
    validation_status = db.Column(db.String(40), nullable=False, default="verified")
    prompt_tokens = db.Column(db.Integer, nullable=True)
    completion_tokens = db.Column(db.Integer, nullable=True)
    latency_ms = db.Column(db.Integer, nullable=False, default=0)
    error_message = db.Column(db.String(255), nullable=True)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    message = db.relationship("ChatMessage", back_populates="ai_response")
    citations = db.relationship(
        "AnswerCitation", back_populates="ai_response", cascade="all, delete-orphan"
    )
    feedbacks = db.relationship(
        "AnswerFeedback", back_populates="ai_response", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<AIResponse id={self.id} status={self.validation_status}>"


class AnswerCitation(db.Model):
    """Verified (or flagged) legal citation attached to an AIResponse."""

    __tablename__ = "answer_citations"

    id = db.Column(db.Integer, primary_key=True)
    ai_response_id = db.Column(
        db.Integer,
        db.ForeignKey("ai_responses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    act_id = db.Column(
        db.Integer, db.ForeignKey("legal_acts.id", ondelete="SET NULL"), nullable=True, index=True
    )
    section_id = db.Column(
        db.Integer, db.ForeignKey("legal_sections.id", ondelete="SET NULL"), nullable=True, index=True
    )
    chunk_id = db.Column(
        db.Integer, db.ForeignKey("legal_chunks.id", ondelete="SET NULL"), nullable=True
    )
    cited_act_title = db.Column(db.String(255), nullable=False)
    cited_section_number = db.Column(db.String(64), nullable=False)
    excerpt = db.Column(db.Text, nullable=True)
    source_url = db.Column(db.String(500), nullable=True)
    relevance_score = db.Column(db.Float, nullable=True)
    is_verified = db.Column(db.Boolean, nullable=False, default=False)
    validation_note = db.Column(db.String(255), nullable=True)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    ai_response = db.relationship("AIResponse", back_populates="citations")
    act = db.relationship("LegalAct")
    section = db.relationship("LegalSection")
    chunk = db.relationship("LegalChunk")

    def __repr__(self) -> str:
        return f"<AnswerCitation {self.cited_act_title} s.{self.cited_section_number}>"


class AnswerFeedback(db.Model):
    """User or legal reviewer rating on an AIResponse."""

    __tablename__ = "answer_feedbacks"
    __table_args__ = (
        db.UniqueConstraint("ai_response_id", "user_id", name="uq_feedback_response_user"),
    )

    id = db.Column(db.Integer, primary_key=True)
    ai_response_id = db.Column(
        db.Integer,
        db.ForeignKey("ai_responses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    rating = db.Column(db.Integer, nullable=False, default=5)
    is_helpful = db.Column(db.Boolean, nullable=False, default=True)
    citation_accurate = db.Column(db.Boolean, nullable=False, default=True)
    comment = db.Column(db.Text, nullable=True)
    review_status = db.Column(db.String(32), nullable=False, default="pending", index=True)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    ai_response = db.relationship("AIResponse", back_populates="feedbacks")
    user = db.relationship("User", back_populates="answer_feedbacks")

    def __repr__(self) -> str:
        return f"<AnswerFeedback resp={self.ai_response_id} helpful={self.is_helpful}>"
