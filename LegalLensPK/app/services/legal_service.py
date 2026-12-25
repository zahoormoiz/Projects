"""Service layer for Pakistani legal library browsing, keyword search, and statutory CRUD."""
from __future__ import annotations

from sqlalchemy import or_

from app.extensions import db
from app.models.legal_documents import (
    DocumentVersion,
    LegalAct,
    LegalChapter,
    LegalSection,
    LegalSubsection,
)
from app.models.legal_taxonomy import ActCategory, Jurisdiction, LegalCategory


def search_legal_library(
    query: str = "",
    jurisdiction_id: int | None = None,
    category_id: int | None = None,
    year: int | None = None,
    published_only: bool = True,
):
    """Keyword + metadata SQLAlchemy query across Acts and Sections."""
    act_q = LegalAct.query
    if published_only:
        act_q = act_q.filter(LegalAct.is_published.is_(True))
    if jurisdiction_id:
        act_q = act_q.filter(LegalAct.jurisdiction_id == jurisdiction_id)
    if category_id:
        act_q = act_q.join(ActCategory).filter(ActCategory.category_id == category_id)
    if year:
        act_q = act_q.filter(LegalAct.year == year)
    if query:
        like = f"%{query.strip()}%"
        act_q = act_q.filter(
            or_(
                LegalAct.title.ilike(like),
                LegalAct.short_title.ilike(like),
                LegalAct.act_number.ilike(like),
                LegalAct.summary.ilike(like),
            )
        )
    acts = act_q.order_by(LegalAct.is_featured.desc(), LegalAct.year.desc()).all()

    sections = []
    if query:
        like = f"%{query.strip()}%"
        sec_q = LegalSection.query.join(LegalAct)
        if published_only:
            sec_q = sec_q.filter(LegalAct.is_published.is_(True))
        if jurisdiction_id:
            sec_q = sec_q.filter(LegalAct.jurisdiction_id == jurisdiction_id)
        if category_id:
            sec_q = sec_q.join(ActCategory, ActCategory.act_id == LegalAct.id).filter(
                ActCategory.category_id == category_id
            )
        sections = (
            sec_q.filter(
                or_(
                    LegalSection.section_number.ilike(like),
                    LegalSection.title.ilike(like),
                    LegalSection.full_text.ilike(like),
                    LegalSection.plain_english_summary.ilike(like),
                )
            )
            .order_by(LegalSection.act_id.asc(), LegalSection.sort_order.asc())
            .limit(40)
            .all()
        )
    return acts, sections


def get_act_hierarchy(act: LegalAct) -> list[dict]:
    """Return nested chapters and sections for the current version of a LegalAct."""
    version = act.current_version
    if not version:
        return []
    chapters = (
        LegalChapter.query.filter_by(version_id=version.id)
        .order_by(LegalChapter.sort_order.asc())
        .all()
    )
    result = []
    for chap in chapters:
        secs = (
            LegalSection.query.filter_by(chapter_id=chap.id)
            .order_by(LegalSection.sort_order.asc())
            .all()
        )
        result.append({"chapter": chap, "sections": secs})
    return result
