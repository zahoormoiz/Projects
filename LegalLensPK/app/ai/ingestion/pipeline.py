"""Legal document ingestion pipeline into SQLAlchemy and search indexes."""
from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime, timezone

from flask import current_app

from app.ai.ingestion.chunker import chunk_section_text, detect_legal_sections
from app.ai.ingestion.extractor import clean_legal_text, extract_pdf_pages
from app.ai.retrieval.hybrid_retriever import HybridRetriever
from app.extensions import db
from app.models.administration import IngestionLog
from app.models.ai_retrieval import LegalChunk, SearchIndex, SourceReference
from app.models.legal_documents import (
    DocumentVersion,
    LegalAct,
    LegalChapter,
    LegalSection,
)


def ingest_text_into_act(
    act: LegalAct,
    raw_text: str,
    initiated_by_id: int | None = None,
    source_name: str = "structured_text",
    rebuild_index: bool = True,
) -> IngestionLog:
    """Parse statutory text into chapters/sections/chunks for a LegalAct and log ingestion."""
    start = time.perf_counter()
    log = IngestionLog(
        act_id=act.id,
        initiated_by=initiated_by_id,
        source_name=source_name,
        source_type=act.source_type,
        status="started",
    )
    db.session.add(log)
    db.session.flush()

    try:
        cleaned = clean_legal_text(raw_text)
        if len(cleaned) < 30:
            raise ValueError("Extracted legal text is too short or unreadable to publish.")

        version = act.current_version
        if version is None:
            version = DocumentVersion(
                act_id=act.id,
                version_label=f"Consolidated ({act.version_identifier})",
                version_identifier=act.version_identifier,
                source_url=act.source_url,
                source_hash=hashlib.sha256(cleaned.encode("utf-8")).hexdigest(),
                effective_date=act.effective_date,
                verification_date=act.verification_date,
                is_current=True,
            )
            db.session.add(version)
            db.session.flush()

        parsed_blocks = detect_legal_sections(cleaned)
        chapter_cache: dict[str, LegalChapter] = {
            c.chapter_number: c for c in version.chapters
        }
        sections_added = 0
        chunks_added = 0

        for idx, blk in enumerate(parsed_blocks, start=1):
            chap = chapter_cache.get(blk.chapter_number)
            if chap is None:
                chap = LegalChapter(
                    version_id=version.id,
                    chapter_number=blk.chapter_number,
                    title=blk.chapter_title,
                    sort_order=len(chapter_cache) + 1,
                )
                db.session.add(chap)
                db.session.flush()
                chapter_cache[blk.chapter_number] = chap

            existing_sec = LegalSection.query.filter_by(
                chapter_id=chap.id, section_number=blk.section_number
            ).first()
            if existing_sec is None:
                sec = LegalSection(
                    chapter_id=chap.id,
                    act_id=act.id,
                    section_number=blk.section_number,
                    title=blk.section_title,
                    full_text=blk.full_text,
                    sort_order=idx,
                )
                db.session.add(sec)
                db.session.flush()
                sections_added += 1
            else:
                sec = existing_sec
                sec.full_text = blk.full_text
                sec.title = blk.section_title

            # Rebuild chunks for this section
            LegalChunk.query.filter_by(section_id=sec.id).delete()
            chunk_dicts = chunk_section_text(
                act_title=act.title,
                chapter_title=chap.title,
                section_number=sec.section_number,
                section_title=sec.title,
                full_text=sec.full_text,
            )
            for cd in chunk_dicts:
                chunk = LegalChunk(
                    section_id=sec.id,
                    act_id=act.id,
                    chunk_index=cd["chunk_index"],
                    chunk_text=cd["chunk_text"],
                    token_count=cd["token_count"],
                    char_count=cd["char_count"],
                    heading_context=cd["heading_context"],
                    language=act.language,
                    metadata_json=json.dumps(
                        {"act_short_title": act.short_title, "section_number": sec.section_number}
                    ),
                )
                db.session.add(chunk)
                db.session.flush()
                db.session.add(
                    SourceReference(
                        chunk_id=chunk.id,
                        act_id=act.id,
                        source_title=act.title,
                        source_url=act.source_url,
                        publisher=act.source_type,
                        verified_by=initiated_by_id,
                        verified_at=datetime.now(timezone.utc),
                    )
                )
                chunks_added += 1

        act.processing_status = "verified"
        log.status = "completed"
        log.sections_extracted = sections_added
        log.chunks_created = chunks_added
        log.duration_ms = int((time.perf_counter() - start) * 1000)
        db.session.commit()

        if rebuild_index:
            rebuild_all_search_indexes()

        return log
    except Exception as exc:
        db.session.rollback()
        act.processing_status = "failed"
        failed_log = IngestionLog(
            act_id=act.id,
            initiated_by=initiated_by_id,
            source_name=source_name,
            source_type=act.source_type,
            status="failed",
            error_message=str(exc),
            duration_ms=int((time.perf_counter() - start) * 1000),
        )
        db.session.add(failed_log)
        db.session.commit()
        return failed_log


def ingest_pdf_into_act(
    act: LegalAct,
    pdf_path: str,
    initiated_by_id: int | None = None,
    rebuild_index: bool = True,
) -> IngestionLog:
    """Extract text from a verified legislative PDF and ingest it into LegalAct."""
    pages, _warnings = extract_pdf_pages(pdf_path, use_ocr_fallback=True)
    combined = "\n\n".join(p.cleaned_text for p in pages if p.cleaned_text)
    return ingest_text_into_act(
        act=act,
        raw_text=combined,
        initiated_by_id=initiated_by_id,
        source_name=pdf_path,
        rebuild_index=rebuild_index,
    )


def rebuild_all_search_indexes() -> dict[str, int]:
    """Rebuild BM25 & FAISS indexes and update SearchIndex metadata records."""
    start = time.perf_counter()
    try:
        index_dir = current_app.config.get("INDEX_FOLDER")
        emb_model = current_app.config.get("EMBEDDING_MODEL_NAME", "")
    except RuntimeError:
        index_dir = None
        emb_model = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

    retriever = HybridRetriever(index_dir=index_dir)
    counts = retriever.rebuild_indexes()
    elapsed_ms = int((time.perf_counter() - start) * 1000)

    act_count = LegalAct.query.filter_by(is_published=True).count()
    now = datetime.now(timezone.utc)

    for idx_name, idx_type, model_str, chunk_cnt in [
        ("bm25_legal_corpus", "bm25", "rank-bm25-okapi", counts["bm25_chunks"]),
        ("faiss_dense_corpus", "faiss_dense", retriever.dense.embedding_service.active_backend or emb_model, counts["dense_chunks"]),
    ]:
        rec = SearchIndex.query.filter_by(name=idx_name).first()
        if rec is None:
            rec = SearchIndex(name=idx_name, index_type=idx_type)
            db.session.add(rec)
        rec.model_name = model_str
        rec.document_count = act_count
        rec.chunk_count = chunk_cnt
        rec.index_path = str(index_dir or "memory")
        rec.status = "ready" if chunk_cnt > 0 else "stale"
        rec.last_built_at = now
        rec.build_duration_ms = elapsed_ms
        rec.notes = f"Built over {act_count} published Acts and {chunk_cnt} chunks."

    db.session.commit()
    return counts
