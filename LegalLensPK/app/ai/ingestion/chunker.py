"""Section-aware legal structure detection and chunking."""
from __future__ import annotations

import re
from dataclasses import dataclass

CHAPTER_RE = re.compile(
    r"^(?:CHAPTER|PART)\s+([IVXLCDM0-9]+)\s*[:.\-\u2014]?\s*(.*)$",
    re.IGNORECASE | re.MULTILINE,
)

SECTION_RE = re.compile(
    r"^(?:Section|Article|Sec\.?|Art\.?)\s+(\d+[A-Za-z\-]*)\s*[.:\-\u2014]\s*(.+)$",
    re.IGNORECASE | re.MULTILINE,
)


@dataclass
class ParsedSectionBlock:
    chapter_number: str
    chapter_title: str
    section_number: str
    section_title: str
    full_text: str


def detect_legal_sections(full_text: str) -> list[ParsedSectionBlock]:
    """Parse raw statutory text into Chapter + Section blocks."""
    lines = (full_text or "").splitlines()
    blocks: list[ParsedSectionBlock] = []

    current_chap_num = "I"
    current_chap_title = "General Provisions"
    current_sec_num: str | None = None
    current_sec_title = ""
    buffer: list[str] = []

    def _flush():
        nonlocal buffer
        if current_sec_num is not None:
            body = "\n".join(buffer).strip()
            if body:
                blocks.append(
                    ParsedSectionBlock(
                        chapter_number=current_chap_num,
                        chapter_title=current_chap_title,
                        section_number=current_sec_num,
                        section_title=current_sec_title or f"Section {current_sec_num}",
                        full_text=body,
                    )
                )
        buffer = []

    for line in lines:
        stripped = line.strip()
        if not stripped:
            if buffer:
                buffer.append("")
            continue

        chap_m = CHAPTER_RE.match(stripped)
        if chap_m:
            _flush()
            current_sec_num = None
            current_chap_num = chap_m.group(1).strip()
            current_chap_title = chap_m.group(2).strip() or f"Chapter {current_chap_num}"
            continue

        sec_m = SECTION_RE.match(stripped)
        if sec_m:
            _flush()
            current_sec_num = sec_m.group(1).strip()
            current_sec_title = sec_m.group(2).strip()[:240]
            buffer = [stripped]
            continue

        buffer.append(stripped)

    _flush()

    if not blocks and full_text.strip():
        blocks.append(
            ParsedSectionBlock(
                chapter_number="I",
                chapter_title="General Text",
                section_number="1",
                section_title="Extracted Statutory Text",
                full_text=full_text.strip(),
            )
        )
    return blocks


def chunk_section_text(
    act_title: str,
    chapter_title: str,
    section_number: str,
    section_title: str,
    full_text: str,
    max_chars: int = 1200,
    overlap_chars: int = 150,
) -> list[dict]:
    """Split a legal section into section-aware chunks preserving heading context."""
    heading_ctx = f"{act_title} > {chapter_title} > Section {section_number}: {section_title}"
    text = (full_text or "").strip()
    if not text:
        return []

    if len(text) <= max_chars:
        return [
            {
                "chunk_index": 0,
                "chunk_text": text,
                "heading_context": heading_ctx[:295],
                "token_count": len(text.split()),
                "char_count": len(text),
            }
        ]

    chunks: list[dict] = []
    start = 0
    idx = 0
    while start < len(text):
        end = min(len(text), start + max_chars)
        if end < len(text):
            split_at = text.rfind("\n", start, end)
            if split_at <= start + int(max_chars * 0.5):
                split_at = text.rfind(". ", start, end)
            if split_at > start + int(max_chars * 0.4):
                end = split_at + 1

        piece = text[start:end].strip()
        if piece:
            chunks.append(
                {
                    "chunk_index": idx,
                    "chunk_text": piece,
                    "heading_context": heading_ctx[:295],
                    "token_count": len(piece.split()),
                    "char_count": len(piece),
                }
            )
            idx += 1
        if end >= len(text):
            break
        start = max(end - overlap_chars, start + 1)
    return chunks
