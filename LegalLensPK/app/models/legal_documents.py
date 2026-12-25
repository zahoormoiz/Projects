"""Module B — Pakistani Legal Documents hierarchy models."""
from __future__ import annotations

from datetime import datetime, timezone

from app.extensions import db


class LegalAct(db.Model):
    """Primary legislative enactment or constitutional instrument."""

    __tablename__ = "legal_acts"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(255), nullable=False, index=True)
    short_title = db.Column(db.String(120), nullable=False, index=True)
    act_number = db.Column(db.String(80), nullable=True)
    year = db.Column(db.Integer, nullable=False, index=True)
    jurisdiction_id = db.Column(
        db.Integer, db.ForeignKey("jurisdictions.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    language = db.Column(db.String(32), nullable=False, default="en")
    source_url = db.Column(db.String(500), nullable=False)
    source_type = db.Column(db.String(64), nullable=False, default="official_gazette")
    version_identifier = db.Column(db.String(80), nullable=False)
    verification_date = db.Column(db.Date, nullable=True)
    effective_date = db.Column(db.Date, nullable=True)
    amendment_status = db.Column(db.String(120), nullable=False, default="Verified baseline")
    processing_status = db.Column(db.String(32), nullable=False, default="verified", index=True)
    summary = db.Column(db.Text, nullable=True)
    is_featured = db.Column(db.Boolean, nullable=False, default=False)
    is_published = db.Column(db.Boolean, nullable=False, default=True, index=True)
    created_by = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    jurisdiction = db.relationship("Jurisdiction", back_populates="legal_acts")
    creator = db.relationship("User")
    versions = db.relationship(
        "DocumentVersion",
        back_populates="act",
        cascade="all, delete-orphan",
        order_by="DocumentVersion.created_at.desc()",
    )
    sections = db.relationship(
        "LegalSection", back_populates="act", cascade="all, delete-orphan"
    )
    chunks = db.relationship("LegalChunk", back_populates="act", cascade="all, delete-orphan")
    source_references = db.relationship(
        "SourceReference", back_populates="act", cascade="all, delete-orphan"
    )
    act_categories = db.relationship(
        "ActCategory", back_populates="act", cascade="all, delete-orphan"
    )
    ingestion_logs = db.relationship(
        "IngestionLog", back_populates="act", cascade="all, delete-orphan"
    )

    @property
    def current_version(self) -> DocumentVersion | None:
        for v in self.versions:
            if v.is_current:
                return v
        return self.versions[0] if self.versions else None

    def __repr__(self) -> str:
        return f"<LegalAct {self.short_title} ({self.year})>"


class DocumentVersion(db.Model):
    """Specific consolidated or amended version of a LegalAct."""

    __tablename__ = "document_versions"
    __table_args__ = (
        db.UniqueConstraint("act_id", "version_identifier", name="uq_act_version_identifier"),
    )

    id = db.Column(db.Integer, primary_key=True)
    act_id = db.Column(
        db.Integer, db.ForeignKey("legal_acts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_label = db.Column(db.String(120), nullable=False)
    version_identifier = db.Column(db.String(80), nullable=False)
    effective_date = db.Column(db.Date, nullable=True)
    verification_date = db.Column(db.Date, nullable=True)
    amendment_notes = db.Column(db.Text, nullable=True)
    source_url = db.Column(db.String(500), nullable=True)
    source_hash = db.Column(db.String(64), nullable=True)
    is_current = db.Column(db.Boolean, nullable=False, default=True, index=True)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    act = db.relationship("LegalAct", back_populates="versions")
    chapters = db.relationship(
        "LegalChapter",
        back_populates="version",
        cascade="all, delete-orphan",
        order_by="LegalChapter.sort_order.asc()",
    )

    def __repr__(self) -> str:
        return f"<DocumentVersion {self.version_identifier} (act={self.act_id})>"


class LegalChapter(db.Model):
    """Part or Chapter within a DocumentVersion."""

    __tablename__ = "legal_chapters"
    __table_args__ = (
        db.UniqueConstraint("version_id", "chapter_number", name="uq_version_chapter_number"),
    )

    id = db.Column(db.Integer, primary_key=True)
    version_id = db.Column(
        db.Integer,
        db.ForeignKey("document_versions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    chapter_number = db.Column(db.String(40), nullable=False)
    title = db.Column(db.String(255), nullable=False)
    sort_order = db.Column(db.Integer, nullable=False, default=1)
    summary = db.Column(db.Text, nullable=True)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    version = db.relationship("DocumentVersion", back_populates="chapters")
    sections = db.relationship(
        "LegalSection",
        back_populates="chapter",
        cascade="all, delete-orphan",
        order_by="LegalSection.sort_order.asc()",
    )

    def __repr__(self) -> str:
        return f"<LegalChapter {self.chapter_number}: {self.title[:40]}>"


class LegalSection(db.Model):
    """Article or Section within a LegalChapter."""

    __tablename__ = "legal_sections"
    __table_args__ = (
        db.UniqueConstraint("chapter_id", "section_number", name="uq_chapter_section_number"),
    )

    id = db.Column(db.Integer, primary_key=True)
    chapter_id = db.Column(
        db.Integer,
        db.ForeignKey("legal_chapters.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    act_id = db.Column(
        db.Integer, db.ForeignKey("legal_acts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    section_number = db.Column(db.String(40), nullable=False, index=True)
    title = db.Column(db.String(255), nullable=False, index=True)
    full_text = db.Column(db.Text, nullable=False)
    plain_english_summary = db.Column(db.Text, nullable=True)
    urdu_summary = db.Column(db.Text, nullable=True)
    penalty_summary = db.Column(db.String(255), nullable=True)
    sort_order = db.Column(db.Integer, nullable=False, default=1)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    chapter = db.relationship("LegalChapter", back_populates="sections")
    act = db.relationship("LegalAct", back_populates="sections")
    subsections = db.relationship(
        "LegalSubsection",
        back_populates="section",
        cascade="all, delete-orphan",
        order_by="LegalSubsection.sort_order.asc()",
    )
    chunks = db.relationship("LegalChunk", back_populates="section", cascade="all, delete-orphan")
    bookmarks = db.relationship("Bookmark", back_populates="section", cascade="all, delete-orphan")
    notes = db.relationship("ResearchNote", back_populates="section")

    def __repr__(self) -> str:
        return f"<LegalSection {self.section_number} - {self.title[:40]}>"


class LegalSubsection(db.Model):
    """Clause or subsection belonging to a LegalSection."""

    __tablename__ = "legal_subsections"
    __table_args__ = (
        db.UniqueConstraint("section_id", "subsection_label", name="uq_section_subsection_label"),
    )

    id = db.Column(db.Integer, primary_key=True)
    section_id = db.Column(
        db.Integer,
        db.ForeignKey("legal_sections.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    subsection_label = db.Column(db.String(32), nullable=False)
    content = db.Column(db.Text, nullable=False)
    sort_order = db.Column(db.Integer, nullable=False, default=1)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    section = db.relationship("LegalSection", back_populates="subsections")

    def __repr__(self) -> str:
        return f"<LegalSubsection {self.subsection_label} (section={self.section_id})>"
