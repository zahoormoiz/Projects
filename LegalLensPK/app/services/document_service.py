"""Private PDF upload, PyMuPDF/OCR extraction, summarization, and document-scoped Q&A."""
from __future__ import annotations

import hashlib
import json
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

from flask import current_app, request
from werkzeug.utils import secure_filename

from app.ai.generation.gemini_service import GeminiService
from app.ai.ingestion.extractor import extract_pdf_pages
from app.extensions import db
from app.models.uploads import (
    DocumentAccessLog,
    DocumentSummary,
    ExtractedDocumentText,
    ProcessingJob,
    UploadedDocument,
)


def is_allowed_pdf(filename: str, file_stream) -> tuple[bool, str]:
    """Validate extension and PDF magic header (%PDF-) without trusting client headers."""
    if not filename or "." not in filename:
        return False, "Invalid filename."
    ext = filename.rsplit(".", 1)[1].lower()
    if ext != "pdf":
        return False, "Only PDF files (.pdf) are permitted."

    pos = file_stream.tell()
    header = file_stream.read(5)
    file_stream.seek(pos)
    if header != b"%PDF-":
        return False, "Uploaded file does not have a valid PDF signature (%PDF-)."
    return True, ""


def log_document_access(doc_id: int, user_id: int, action: str) -> None:
    ip_addr = None
    try:
        ip_addr = request.headers.get("X-Forwarded-For", request.remote_addr)
    except RuntimeError:
        pass
    db.session.add(
        DocumentAccessLog(
            uploaded_document_id=doc_id,
            user_id=user_id,
            action=action,
            ip_address=ip_addr,
        )
    )
    db.session.commit()


def save_and_process_uploaded_pdf(
    user_id: int,
    file_storage,
    title: str,
    description: str = "",
) -> UploadedDocument:
    """Persist PDF securely per user, extract pages via PyMuPDF/OCR, and generate summary."""
    raw_name = secure_filename(file_storage.filename or "document.pdf")
    if not raw_name.lower().endswith(".pdf"):
        raw_name = f"{raw_name}.pdf"

    stored_name = f"u{user_id}_{uuid.uuid4().hex}_{raw_name}"
    upload_root = Path(current_app.config["UPLOAD_FOLDER"]) / f"user_{user_id}"
    upload_root.mkdir(parents=True, exist_ok=True)
    dest_path = upload_root / stored_name

    file_bytes = file_storage.read()
    sha256 = hashlib.sha256(file_bytes).hexdigest()
    with open(dest_path, "wb") as f:
        f.write(file_bytes)

    doc = UploadedDocument(
        user_id=user_id,
        title=title.strip() or raw_name,
        description=description.strip() or None,
        original_filename=raw_name,
        stored_filename=stored_name,
        storage_path=str(dest_path),
        mime_type="application/pdf",
        file_size_bytes=len(file_bytes),
        sha256_hash=sha256,
        processing_status="processing",
    )
    db.session.add(doc)
    db.session.flush()

    extract_job = ProcessingJob(
        uploaded_document_id=doc.id,
        job_type="extract_text",
        status="running",
        started_at=datetime.now(timezone.utc),
    )
    db.session.add(extract_job)
    db.session.commit()

    try:
        pages, warnings = extract_pdf_pages(str(dest_path), use_ocr_fallback=True)
        for p in pages:
            db.session.add(
                ExtractedDocumentText(
                    uploaded_document_id=doc.id,
                    page_number=p.page_number,
                    extraction_method=p.extraction_method,
                    raw_text=p.raw_text,
                    cleaned_text=p.cleaned_text,
                    char_count=len(p.cleaned_text),
                )
            )
        doc.page_count = len(pages)
        extract_job.status = "completed"
        extract_job.completed_at = datetime.now(timezone.utc)
        extract_job.metrics_json = json.dumps(
            {"page_count": len(pages), "warnings": warnings}
        )

        combined_text = "\n\n".join(p.cleaned_text for p in pages if p.cleaned_text)
        _create_document_summary(doc, combined_text)

        doc.processing_status = "completed"
        db.session.commit()
    except Exception as exc:
        extract_job.status = "failed"
        extract_job.completed_at = datetime.now(timezone.utc)
        extract_job.error_message = str(exc)
        doc.processing_status = "failed"
        db.session.commit()

    log_document_access(doc.id, user_id, "upload")
    return doc


def _create_document_summary(doc: UploadedDocument, combined_text: str) -> DocumentSummary:
    """Summarize document with Gemini if configured, or deterministic extractive fallback."""
    sum_job = ProcessingJob(
        uploaded_document_id=doc.id,
        job_type="summarize",
        status="running",
        started_at=datetime.now(timezone.utc),
    )
    db.session.add(sum_job)

    if not combined_text.strip():
        summary = DocumentSummary(
            uploaded_document_id=doc.id,
            model_name="extractive-fallback",
            executive_summary="No extractable text was detected in this PDF (it may be an image-only scan without OCR support).",
            key_clauses_json=json.dumps([]),
            legal_risks_or_notes="Upload a text-selectable PDF or enable Tesseract OCR for scanned pages.",
            is_ai_generated=False,
        )
        db.session.add(summary)
        sum_job.status = "completed"
        sum_job.completed_at = datetime.now(timezone.utc)
        return summary

    gemini = GeminiService()
    res = gemini.generate_document_summary(doc.title, combined_text)
    if res.success and res.simple_explanation:
        summary = DocumentSummary(
            uploaded_document_id=doc.id,
            model_name=res.model_name,
            executive_summary=res.simple_explanation,
            key_clauses_json=json.dumps(res.citations),
            legal_risks_or_notes=res.statutory_basis or "Generated strictly from extracted document pages.",
            is_ai_generated=True,
        )
    else:
        sentences = [
            s.strip()
            for s in re.split(r"(?<=[.!?])\s+", combined_text)
            if len(s.strip()) > 30
        ]
        preview = " ".join(sentences[:5]) if sentences else combined_text[:800]
        headings = re.findall(r"(?m)^(?:Section|Clause|Article|CHAPTER|PART)\s+.+$", combined_text)[:8]
        summary = DocumentSummary(
            uploaded_document_id=doc.id,
            model_name="local-extractive-summary",
            executive_summary=preview[:1500],
            key_clauses_json=json.dumps(headings),
            legal_risks_or_notes=(
                res.error_message
                or "Extractive summary generated from the uploaded document text."
            ),
            is_ai_generated=False,
        )
    db.session.add(summary)
    sum_job.status = "completed"
    sum_job.completed_at = datetime.now(timezone.utc)
    return summary


def answer_document_question(doc: UploadedDocument, question: str) -> dict:
    """Retrieve matching pages from an UploadedDocument and generate grounded Q&A."""
    pages = doc.extracted_pages
    if not pages:
        return {
            "answer": "This document has no extracted text pages available for Q&A.",
            "pages": [],
            "model_name": "none",
            "is_ai": False,
        }

    q_terms = {w.lower() for w in re.findall(r"[\w\u0600-\u06FF]+", question) if len(w) > 2}
    scored_pages = []
    for p in pages:
        text_lower = p.cleaned_text.lower()
        hits = sum(1 for t in q_terms if t in text_lower)
        scored_pages.append((hits, p))

    scored_pages.sort(key=lambda pair: (pair[0], -pair[1].page_number), reverse=True)
    top_pages = [p for hits, p in scored_pages[:5] if hits > 0]
    if not top_pages:
        top_pages = pages[:3]

    page_payload = [
        {"page_number": p.page_number, "text": p.cleaned_text[:3000]} for p in top_pages
    ]

    gemini = GeminiService()
    res = gemini.generate_document_qa(doc.title, question, page_payload)
    if res.success:
        return {
            "answer": res.simple_explanation,
            "basis": res.statutory_basis,
            "insufficient_evidence": res.insufficient_evidence,
            "pages": page_payload,
            "model_name": res.model_name,
            "is_ai": True,
        }

    # Extractive fallback when Gemini unavailable
    excerpts = []
    for p in top_pages[:3]:
        snippet = p.cleaned_text[:500].replace("\n", " ")
        excerpts.append(f"[Page {p.page_number}] {snippet}...")
    return {
        "answer": (
            f"{res.error_message}\n\nRelevant document excerpts matching your query:\n\n"
            + "\n\n".join(excerpts)
        ),
        "basis": f"Matched {len(top_pages)} page(s) locally.",
        "insufficient_evidence": False,
        "pages": page_payload,
        "model_name": "local-page-retrieval",
        "is_ai": False,
    }


def delete_uploaded_document(doc: UploadedDocument) -> None:
    """Safely remove stored PDF file on disk and delete database record."""
    try:
        if doc.storage_path and os.path.exists(doc.storage_path):
            os.remove(doc.storage_path)
    except OSError:
        pass
    db.session.delete(doc)
    db.session.commit()
