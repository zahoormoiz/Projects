"""PDF text extraction using PyMuPDF with clean normalization and optional OCR fallback."""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class ExtractedPage:
    page_number: int
    raw_text: str
    cleaned_text: str
    extraction_method: str  # "pymupdf" or "ocr_tesseract"


def clean_legal_text(text: str) -> str:
    """Remove PDF extraction artifacts while preserving section structure."""
    if not text:
        return ""
    # Rejoin hyphenated line breaks
    cleaned = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", text)
    # Remove isolated page numbers on their own lines
    cleaned = re.sub(r"(?m)^\s*(?:Page\s+\d+(?:\s+of\s+\d+)?|\d{1,4})\s*$", "", cleaned)
    # Normalize multiple spaces/newlines
    cleaned = re.sub(r"[ \t]+", " ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def extract_pdf_pages(file_path: str, use_ocr_fallback: bool = True) -> tuple[list[ExtractedPage], list[str]]:
    """Extract text page-by-page from a PDF using PyMuPDF, falling back to OCR for scanned pages."""
    import fitz  # PyMuPDF

    pages: list[ExtractedPage] = []
    warnings: list[str] = []

    doc = fitz.open(file_path)
    try:
        for idx, page in enumerate(doc, start=1):
            raw_text = page.get_text("text") or ""
            method = "pymupdf"
            cleaned = clean_legal_text(raw_text)

            if len(cleaned) < 40 and use_ocr_fallback:
                ocr_text, ocr_err = _try_ocr_page(page)
                if ocr_text:
                    raw_text = ocr_text
                    cleaned = clean_legal_text(ocr_text)
                    method = "ocr_tesseract"
                elif ocr_err and ocr_err not in warnings:
                    warnings.append(ocr_err)

            pages.append(
                ExtractedPage(
                    page_number=idx,
                    raw_text=raw_text,
                    cleaned_text=cleaned,
                    extraction_method=method,
                )
            )
    finally:
        doc.close()

    return pages, warnings


def _try_ocr_page(page) -> tuple[str, str | None]:
    """Render page pixmap and run pytesseract if Tesseract binary is installed."""
    try:
        import io
        from PIL import Image
        import pytesseract

        pix = page.get_pixmap(dpi=200)
        img = Image.open(io.BytesIO(pix.tobytes("png")))
        text = pytesseract.image_to_string(img, lang="eng")
        return text, None
    except Exception as exc:
        logger.info("OCR fallback skipped (%s): %s", exc.__class__.__name__, exc)
        return "", f"OCR fallback unavailable ({exc.__class__.__name__}); scanned pages may contain limited text."
