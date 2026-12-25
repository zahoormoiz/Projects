"""Research Workspace service: folders, saved research, bookmarks, notes, tags, and report export."""
from __future__ import annotations

import re
from datetime import datetime, timezone

from app.ai.generation.rag_pipeline import DISCLAIMER_TEXT
from app.extensions import db
from app.models.research import (
    Bookmark,
    ResearchFolder,
    ResearchNote,
    ResearchTag,
    SavedResearch,
)


def slugify_tag(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")
    return slug or "tag"


def attach_tags_to_saved_research(user_id: int, item: SavedResearch, raw_tags: str) -> None:
    """Parse comma-separated tags and attach/create ResearchTag records owned by user_id."""
    names = [t.strip() for t in (raw_tags or "").split(",") if t.strip()]
    item.tags.clear()
    seen: set[str] = set()
    for name in names:
        slug = slugify_tag(name)
        if slug in seen:
            continue
        seen.add(slug)
        tag = ResearchTag.query.filter_by(user_id=user_id, slug=slug).first()
        if tag is None:
            tag = ResearchTag(user_id=user_id, name=name[:60], slug=slug[:64])
            db.session.add(tag)
            db.session.flush()
        item.tags.append(tag)


def build_research_report_markdown(
    user_name: str,
    folder: ResearchFolder | None,
    items: list[SavedResearch],
    notes: list[ResearchNote],
) -> str:
    """Generate a structured, verifiable research report export with disclaimers & URLs."""
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    scope_title = f"Folder: {folder.name}" if folder else "All Saved Legal Research"

    lines = [
        "# LegalLens PK — Legal Research Report",
        f"- **Prepared For:** {user_name}",
        f"- **Scope:** {scope_title}",
        f"- **Retrieval / Export Date:** {generated_at}",
        "",
        f"> **{DISCLAIMER_TEXT}**",
        "",
        "---",
        "",
        f"## Saved Legal Research Items ({len(items)})",
        "",
    ]
    if not items:
        lines.append("_No saved research items in this selection._\n")

    for idx, item in enumerate(items, start=1):
        lines.append(f"### {idx}. {item.title}")
        if item.question_text:
            lines.append(f"**Research Question:** {item.question_text}\n")
        lines.append(f"**Explanation / Summary:**\n{item.summary_text}\n")
        if item.citation_snapshot:
            lines.append(f"**Legal Acts & Sections Cited:** {item.citation_snapshot}")
        if item.section:
            lines.append(
                f"**Linked Statute:** {item.section.act.title} — Section {item.section.section_number} ({item.section.title})"
            )
            lines.append(f"**Source URL:** {item.section.act.source_url}")
        elif item.source_url:
            lines.append(f"**Source URL:** {item.source_url}")
        lines.append(
            f"**Saved Date:** {item.created_at.strftime('%Y-%m-%d %H:%M UTC') if item.created_at else 'N/A'}"
        )
        if item.tags:
            lines.append("**Tags:** " + ", ".join(t.name for t in item.tags))
        lines.append("\n---\n")

    if notes:
        lines.append(f"## Research Notes ({len(notes)})\n")
        for n in notes:
            lines.append(f"### {n.title}")
            lines.append(n.content)
            lines.append("")

    return "\n".join(lines)
