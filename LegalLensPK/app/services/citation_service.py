"""Citation formatting and lookup utilities."""
from __future__ import annotations

from app.models.legal_documents import LegalSection


def format_citation_snapshot(citations) -> str:
    """Create a human-readable snapshot string of verified citations."""
    parts = []
    for c in citations or []:
        act_title = getattr(c, "cited_act_title", None) or (c.get("cited_act_title") if isinstance(c, dict) else "")
        sec_num = getattr(c, "cited_section_number", None) or (c.get("cited_section_number") if isinstance(c, dict) else "")
        if act_title and sec_num:
            parts.append(f"{act_title} (Section {sec_num})")
    return "; ".join(parts)


def resolve_section_url(section_id: int | None) -> str | None:
    if not section_id:
        return None
    sec = LegalSection.query.get(section_id)
    return sec.act.source_url if sec and sec.act else None
