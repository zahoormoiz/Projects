"""Citation verification against retrieved evidence and SQLAlchemy legal corpus."""
from __future__ import annotations

from dataclasses import dataclass, field

from app.ai.retrieval.bm25_retriever import RetrievalCandidate
from app.models.legal_documents import LegalAct, LegalSection


@dataclass
class VerifiedCitation:
    """Validated citation bound to real DB records and retrieved chunks."""

    act_id: int | None
    section_id: int | None
    chunk_id: int | None
    cited_act_title: str
    cited_section_number: str
    excerpt: str
    source_url: str
    relevance_score: float
    is_verified: bool
    validation_note: str


@dataclass
class CitationValidationReport:
    """Outcome of strict citation validation."""

    verified_citations: list[VerifiedCitation] = field(default_factory=list)
    rejected_citations: list[VerifiedCitation] = field(default_factory=list)
    validation_status: str = "verified"  # verified, partially_filtered, rejected_insufficient


class CitationValidator:
    """Never trusts LLM citations blindly; checks retrieved pool + SQLAlchemy DB."""

    def validate(
        self,
        llm_citations: list[dict],
        retrieved_candidates: list[RetrievalCandidate],
    ) -> CitationValidationReport:
        candidate_by_index = {idx: c for idx, c in enumerate(retrieved_candidates, start=1)}
        candidates_by_sec = {
            (c.act_id, c.section_number.strip().lower()): c for c in retrieved_candidates
        }

        verified: list[VerifiedCitation] = []
        rejected: list[VerifiedCitation] = []
        seen_section_ids: set[int] = set()

        for raw in llm_citations or []:
            src_idx = raw.get("source_index")
            act_title = str(raw.get("act_title") or "").strip()
            sec_num = str(raw.get("section_number") or "").strip()
            quote = str(raw.get("quote") or "").strip()

            matched_cand: RetrievalCandidate | None = None
            if isinstance(src_idx, int) and src_idx in candidate_by_index:
                cand = candidate_by_index[src_idx]
                # Ensure section number isn't hallucinated if specified
                if not sec_num or sec_num.lower() in cand.section_number.lower() or cand.section_number.lower() in sec_num.lower():
                    matched_cand = cand

            if matched_cand is None and act_title and sec_num:
                for c in retrieved_candidates:
                    if (
                        act_title.lower() in c.act_title.lower()
                        or c.short_title_match(act_title)
                        if hasattr(c, "short_title_match")
                        else (act_title.lower() in c.act_title.lower() or act_title.lower() in c.act_short_title.lower())
                    ) and c.section_number.strip().lower() == sec_num.lower():
                        matched_cand = c
                        break

            if matched_cand is None:
                rejected.append(
                    VerifiedCitation(
                        act_id=None,
                        section_id=None,
                        chunk_id=None,
                        cited_act_title=act_title or "Unknown Act",
                        cited_section_number=sec_num or "Unknown",
                        excerpt=quote[:300],
                        source_url="",
                        relevance_score=0.0,
                        is_verified=False,
                        validation_note="Rejected: citation does not match any retrieved evidence passage.",
                    )
                )
                continue

            # Cross-check against live SQLAlchemy database
            db_section = LegalSection.query.filter_by(
                id=matched_cand.section_id, act_id=matched_cand.act_id
            ).first()
            db_act = LegalAct.query.filter_by(id=matched_cand.act_id, is_published=True).first()

            if db_section is None or db_act is None or not db_act.source_url:
                rejected.append(
                    VerifiedCitation(
                        act_id=matched_cand.act_id,
                        section_id=matched_cand.section_id,
                        chunk_id=matched_cand.chunk_id,
                        cited_act_title=act_title or matched_cand.act_title,
                        cited_section_number=sec_num or matched_cand.section_number,
                        excerpt=quote[:300],
                        source_url="",
                        relevance_score=matched_cand.final_score,
                        is_verified=False,
                        validation_note="Rejected: Act, Section, or Source URL missing in verified database.",
                    )
                )
                continue

            if db_section.id in seen_section_ids:
                continue
            seen_section_ids.add(db_section.id)

            verified.append(
                VerifiedCitation(
                    act_id=db_act.id,
                    section_id=db_section.id,
                    chunk_id=matched_cand.chunk_id,
                    cited_act_title=db_act.title,
                    cited_section_number=db_section.section_number,
                    excerpt=(quote or matched_cand.chunk_text)[:400],
                    source_url=db_act.source_url,
                    relevance_score=float(matched_cand.final_score),
                    is_verified=True,
                    validation_note="Verified against retrieved evidence and statutory database.",
                )
            )

        if verified and not rejected:
            status = "verified"
        elif verified and rejected:
            status = "partially_filtered"
        elif not verified and not llm_citations and retrieved_candidates:
            # Backfill from top retrieved candidates when model didn't return structured citations
            for cand in retrieved_candidates[:3]:
                db_section = LegalSection.query.filter_by(id=cand.section_id).first()
                db_act = LegalAct.query.filter_by(id=cand.act_id, is_published=True).first()
                if db_section and db_act:
                    verified.append(
                        VerifiedCitation(
                            act_id=db_act.id,
                            section_id=db_section.id,
                            chunk_id=cand.chunk_id,
                            cited_act_title=db_act.title,
                            cited_section_number=db_section.section_number,
                            excerpt=cand.chunk_text[:400],
                            source_url=db_act.source_url,
                            relevance_score=float(cand.final_score),
                            is_verified=True,
                            validation_note="Grounded from top verified retrieved statutory evidence.",
                        )
                    )
            status = "verified" if verified else "rejected_insufficient"
        else:
            status = "rejected_insufficient"

        return CitationValidationReport(
            verified_citations=verified,
            rejected_citations=rejected,
            validation_status=status,
        )
