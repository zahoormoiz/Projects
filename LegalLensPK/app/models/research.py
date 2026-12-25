"""Module E — Research Workspace models: Folders, Saved Research, Bookmarks, Notes, Tags."""
from __future__ import annotations

from datetime import datetime, timezone

from app.extensions import db

saved_research_tags = db.Table(
    "saved_research_tags",
    db.Column(
        "saved_research_id",
        db.Integer,
        db.ForeignKey("saved_research.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    db.Column(
        "tag_id",
        db.Integer,
        db.ForeignKey("research_tags.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)


class ResearchFolder(db.Model):
    """User-owned folder for organizing legal research."""

    __tablename__ = "research_folders"
    __table_args__ = (
        db.UniqueConstraint("user_id", "name", name="uq_user_folder_name"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name = db.Column(db.String(120), nullable=False)
    description = db.Column(db.String(255), nullable=True)
    color = db.Column(db.String(24), nullable=False, default="#18B6A4")
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    user = db.relationship("User", back_populates="research_folders")
    saved_items = db.relationship(
        "SavedResearch", back_populates="folder", cascade="all, delete-orphan"
    )
    notes = db.relationship("ResearchNote", back_populates="folder")

    def __repr__(self) -> str:
        return f"<ResearchFolder {self.name} (user={self.user_id})>"


class SavedResearch(db.Model):
    """Saved AI Q&A or legal provision inside a user's workspace."""

    __tablename__ = "saved_research"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    folder_id = db.Column(
        db.Integer,
        db.ForeignKey("research_folders.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    ai_response_id = db.Column(
        db.Integer, db.ForeignKey("ai_responses.id", ondelete="SET NULL"), nullable=True
    )
    section_id = db.Column(
        db.Integer, db.ForeignKey("legal_sections.id", ondelete="SET NULL"), nullable=True
    )
    title = db.Column(db.String(200), nullable=False)
    question_text = db.Column(db.Text, nullable=True)
    summary_text = db.Column(db.Text, nullable=False)
    citation_snapshot = db.Column(db.Text, nullable=True)
    source_url = db.Column(db.String(500), nullable=True)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    user = db.relationship("User", back_populates="saved_research_items")
    folder = db.relationship("ResearchFolder", back_populates="saved_items")
    ai_response = db.relationship("AIResponse")
    section = db.relationship("LegalSection")
    notes = db.relationship(
        "ResearchNote", back_populates="saved_research", cascade="all, delete-orphan"
    )
    tags = db.relationship(
        "ResearchTag", secondary=saved_research_tags, back_populates="saved_items", lazy="selectin"
    )

    def __repr__(self) -> str:
        return f"<SavedResearch {self.title[:35]}>"


class Bookmark(db.Model):
    """Quick bookmark pointing to a LegalAct or LegalSection."""

    __tablename__ = "bookmarks"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    act_id = db.Column(
        db.Integer, db.ForeignKey("legal_acts.id", ondelete="CASCADE"), nullable=True, index=True
    )
    section_id = db.Column(
        db.Integer, db.ForeignKey("legal_sections.id", ondelete="CASCADE"), nullable=True, index=True
    )
    label = db.Column(db.String(160), nullable=False)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    user = db.relationship("User", back_populates="bookmarks")
    act = db.relationship("LegalAct")
    section = db.relationship("LegalSection", back_populates="bookmarks")

    def __repr__(self) -> str:
        return f"<Bookmark {self.label[:30]}>"


class ResearchNote(db.Model):
    """Personal legal research note created by a user."""

    __tablename__ = "research_notes"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    folder_id = db.Column(
        db.Integer,
        db.ForeignKey("research_folders.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    saved_research_id = db.Column(
        db.Integer, db.ForeignKey("saved_research.id", ondelete="SET NULL"), nullable=True
    )
    section_id = db.Column(
        db.Integer, db.ForeignKey("legal_sections.id", ondelete="SET NULL"), nullable=True
    )
    title = db.Column(db.String(180), nullable=False)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    user = db.relationship("User", back_populates="research_notes")
    folder = db.relationship("ResearchFolder", back_populates="notes")
    saved_research = db.relationship("SavedResearch", back_populates="notes")
    section = db.relationship("LegalSection", back_populates="notes")

    def __repr__(self) -> str:
        return f"<ResearchNote {self.title[:30]}>"


class ResearchTag(db.Model):
    """User-defined tag for categorizing saved legal research."""

    __tablename__ = "research_tags"
    __table_args__ = (
        db.UniqueConstraint("user_id", "slug", name="uq_user_tag_slug"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name = db.Column(db.String(60), nullable=False)
    slug = db.Column(db.String(64), nullable=False, index=True)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    user = db.relationship("User", back_populates="research_tags")
    saved_items = db.relationship(
        "SavedResearch", secondary=saved_research_tags, back_populates="tags"
    )

    def __repr__(self) -> str:
        return f"<ResearchTag {self.name}>"
