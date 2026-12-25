"""Module G — Legal Topics, Jurisdictions, Keywords, Act Categories, and Curated Collections."""
from __future__ import annotations

from datetime import datetime, timezone

from app.extensions import db

collection_acts = db.Table(
    "collection_acts",
    db.Column(
        "collection_id",
        db.Integer,
        db.ForeignKey("legal_collections.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    db.Column(
        "act_id",
        db.Integer,
        db.ForeignKey("legal_acts.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)


class LegalCategory(db.Model):
    """Legal subject domain (e.g., Constitutional Law, Cybercrime, Criminal Law, Family Law)."""

    __tablename__ = "legal_categories"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False, index=True)
    slug = db.Column(db.String(110), unique=True, nullable=False, index=True)
    description = db.Column(db.String(300), nullable=True)
    icon = db.Column(db.String(60), nullable=False, default="bi-book")
    sort_order = db.Column(db.Integer, nullable=False, default=1)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    act_categories = db.relationship(
        "ActCategory", back_populates="category", cascade="all, delete-orphan"
    )
    keywords = db.relationship("LegalKeyword", back_populates="category")

    def __repr__(self) -> str:
        return f"<LegalCategory {self.name}>"


class Jurisdiction(db.Model):
    """Distinguishes Federal Pakistan legislation from Provincial / ICT legislation."""

    __tablename__ = "jurisdictions"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), unique=True, nullable=False, index=True)
    code = db.Column(db.String(24), unique=True, nullable=False, index=True)
    level = db.Column(db.String(32), nullable=False, default="federal", index=True)
    description = db.Column(db.String(255), nullable=True)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    legal_acts = db.relationship("LegalAct", back_populates="jurisdiction")

    def __repr__(self) -> str:
        return f"<Jurisdiction {self.code}: {self.name}>"


class LegalKeyword(db.Model):
    """Multilingual legal glossary/keyword (English, Urdu, Roman Urdu) linked to categories."""

    __tablename__ = "legal_keywords"

    id = db.Column(db.Integer, primary_key=True)
    term = db.Column(db.String(120), unique=True, nullable=False, index=True)
    language = db.Column(db.String(24), nullable=False, default="en", index=True)
    normalized_term = db.Column(db.String(120), nullable=False, index=True)
    category_id = db.Column(
        db.Integer,
        db.ForeignKey("legal_categories.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    category = db.relationship("LegalCategory", back_populates="keywords")

    def __repr__(self) -> str:
        return f"<LegalKeyword {self.term} ({self.language})>"


class ActCategory(db.Model):
    """Associates a LegalAct with one or more LegalCategories."""

    __tablename__ = "act_categories"
    __table_args__ = (
        db.UniqueConstraint("act_id", "category_id", name="uq_act_category_pair"),
    )

    id = db.Column(db.Integer, primary_key=True)
    act_id = db.Column(
        db.Integer, db.ForeignKey("legal_acts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    category_id = db.Column(
        db.Integer,
        db.ForeignKey("legal_categories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    is_primary = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    act = db.relationship("LegalAct", back_populates="act_categories")
    category = db.relationship("LegalCategory", back_populates="act_categories")

    def __repr__(self) -> str:
        return f"<ActCategory act={self.act_id} cat={self.category_id}>"


class LegalCollection(db.Model):
    """Curated thematic collection of Pakistani Acts (e.g. Digital & Cyber Laws)."""

    __tablename__ = "legal_collections"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), unique=True, nullable=False, index=True)
    slug = db.Column(db.String(130), unique=True, nullable=False, index=True)
    description = db.Column(db.Text, nullable=True)
    curator_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    is_public = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    curator = db.relationship("User")
    acts = db.relationship("LegalAct", secondary=collection_acts, backref="collections")

    def __repr__(self) -> str:
        return f"<LegalCollection {self.name}>"
