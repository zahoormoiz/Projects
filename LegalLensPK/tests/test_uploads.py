"""Tests for Secure PDF Upload, PyMuPDF Extraction, Document Q&A, Ownership, and Deletion."""
from __future__ import annotations

import io
import os

import fitz

from app.models.authentication import User
from app.models.uploads import UploadedDocument


def _make_sample_pdf_bytes(text: str) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), text, fontsize=11)
    buf = doc.tobytes()
    doc.close()
    return buf


def test_pdf_upload_extraction_qa_ownership_and_delete(client, login_as):
    login_as("researcher@legallens.pk", "Research@12345")

    # 1. Reject invalid file extension / non-PDF signature
    bad_resp = client.post(
        "/documents/",
        data={
            "title": "Malicious Script",
            "pdf_file": (io.BytesIO(b"print('not a pdf')"), "evil.txt"),
        },
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert bad_resp.status_code == 200
    assert UploadedDocument.query.filter_by(title="Malicious Script").first() is None

    # 2. Reject fake .pdf without %PDF- magic header
    fake_pdf_resp = client.post(
        "/documents/",
        data={
            "title": "Fake Header PDF",
            "pdf_file": (io.BytesIO(b"NOT_A_REAL_PDF_FILE"), "fake.pdf"),
        },
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert fake_pdf_resp.status_code == 200
    assert b"valid PDF signature" in fake_pdf_resp.data
    assert UploadedDocument.query.filter_by(title="Fake Header PDF").first() is None

    # 3. Upload valid PDF created via PyMuPDF
    pdf_bytes = _make_sample_pdf_bytes(
        "TENANCY AGREEMENT (LAHORE)\nClause 4: Either party may terminate this agreement upon thirty (30) days written notice.\nRent is PKR 65,000 per month."
    )
    ok_resp = client.post(
        "/documents/",
        data={
            "title": "Lahore Tenancy Agreement",
            "description": "Sample residential lease contract",
            "pdf_file": (io.BytesIO(pdf_bytes), "tenancy_agreement.pdf"),
        },
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert ok_resp.status_code == 200
    doc = UploadedDocument.query.filter_by(title="Lahore Tenancy Agreement").first()
    assert doc is not None
    assert doc.page_count == 1
    assert doc.processing_status == "completed"
    assert "thirty (30) days written notice" in doc.extracted_pages[0].cleaned_text
    assert doc.latest_summary is not None
    assert os.path.exists(doc.storage_path)

    # 4. Ask a question about the uploaded PDF
    qa_resp = client.post(
        f"/documents/{doc.id}",
        data={"question": "What is the termination notice period?"},
        follow_redirects=True,
    )
    assert qa_resp.status_code == 200
    assert b"thirty (30) days" in qa_resp.data

    # 5. Cross-user ownership enforcement (another user cannot view or delete this PDF)
    client.post("/auth/logout")
    login_as("reviewer@legallens.pk", "Reviewer@12345")
    assert client.get(f"/documents/{doc.id}").status_code == 403
    assert client.post(f"/documents/{doc.id}/delete").status_code == 403

    # 6. Owner deletes document cleanly (DB + disk cleanup)
    client.post("/auth/logout")
    login_as("researcher@legallens.pk", "Research@12345")
    stored_path = doc.storage_path
    del_resp = client.post(f"/documents/{doc.id}/delete", follow_redirects=True)
    assert del_resp.status_code == 200
    assert UploadedDocument.query.get(doc.id) is None
    assert not os.path.exists(stored_path)
