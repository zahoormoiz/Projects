"""Multilingual query detection and Roman Urdu / Urdu normalization for Pakistani law."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

# Configurable Roman Urdu legal & everyday-term normalization dictionary.
# Maps Roman Urdu terms to English + Urdu/Roman search expansion terms while keeping original words.
ROMAN_URDU_LEXICON: dict[str, str] = {
    "qanoon": "law act statute",
    "kanoon": "law act statute",
    "qanun": "law act statute",
    "ain": "constitution",
    "aaeen": "constitution",
    "saza": "punishment penalty imprisonment fine",
    "saza-e-maut": "death penalty capital punishment",
    "jurmana": "fine penalty",
    "qaid": "imprisonment prison jail",
    "zamanat": "bail",
    "giraftari": "arrest detention",
    "giraftar": "arrest",
    "chori": "theft stolen property",
    "dakaiti": "dacoity robbery",
    "daka": "robbery dacoity",
    "qatal": "murder culpable homicide qatl",
    "qatl": "murder culpable homicide",
    "dhoka": "fraud cheating dishonestly",
    "dhokadhadi": "fraud cheating forgery",
    "jaali": "forgery forged fake false document",
    "jalsaazi": "forgery fraud",
    "rashwat": "bribery corruption",
    "rishwat": "bribery corruption",
    "harasani": "harassment",
    "dhamki": "intimidation threat",
    "cyber": "electronic cybercrime peca",
    "hacking": "unauthorized access electronic system peca",
    "hack": "unauthorized access electronic system",
    "online": "electronic cyber internet",
    "social media": "electronic cyber defamation hate speech",
    "talaq": "divorce talaq dissolution of marriage",
    "khula": "dissolution of marriage khula divorce",
    "nikah": "marriage nikahnama registration",
    "shadi": "marriage",
    "haq mehr": "dower maintenance",
    "mehr": "dower",
    "kharcha": "maintenance",
    "naan nafaqa": "maintenance",
    "wirasat": "inheritance succession",
    "warasat": "inheritance succession",
    "jaidad": "property estate",
    "mulazim": "employee worker workman",
    "mulazmat": "employment service",
    "tankhwah": "wages salary remuneration",
    "naukri": "employment service",
    "daftar": "workplace office",
    "saarif": "consumer buyer",
    "sarif": "consumer buyer",
    "nakara": "defective faulty",
    "munafa": "profit overcharging",
    "adalat": "court magistrate judge",
    "mukadma": "suit case trial proceeding",
    "muqadma": "suit case trial proceeding",
    "faisla": "judgment decree order",
    "appeal": "appeal revision",
    "saboot": "evidence proof",
    "gawah": "witness",
    "bayan": "statement confession",
    "fir": "first information report police cognizable",
    "thana": "police station",
    "dafaa": "section article",
    "dafa": "section article",
    "shiq": "clause subsection",
    "haq": "right fundamental right",
    "huqooq": "rights fundamental rights",
    "azadi": "freedom liberty",
    "izhar": "expression speech",
    "toheen": "defamation contempt",
    "bacha": "child minor",
    "aurat": "woman female",
    "shikayat": "complaint",
    "kya": "what",
    "hai": "is",
    "hain": "are",
    "ki": "of",
    "ka": "of",
    "ke": "of",
    "mein": "in",
    "par": "on",
    "aur": "and",
    "agar": "if",
    "koi": "anyone person",
    "kare": "commits does",
    "karta": "commits does",
}

URDU_SCRIPT_LEXICON: dict[str, str] = {
    "قانون": "law act statute",
    "آئین": "constitution fundamental rights",
    "سزا": "punishment penalty imprisonment",
    "جرمانہ": "fine penalty",
    "قید": "imprisonment jail",
    "ضمانت": "bail",
    "گرفتاری": "arrest",
    "چوری": "theft",
    "قتل": "murder qatl homicide",
    "دھوکہ": "fraud cheating",
    "جعلی": "forgery fake",
    "سائبر": "cyber electronic peca",
    "آن لائن": "online electronic cyber",
    "ہراسانی": "harassment",
    "طلاق": "divorce talaq",
    "خلع": "khula dissolution marriage",
    "نکاح": "nikah marriage",
    "مہر": "dower",
    "نان نفقہ": "maintenance",
    "صارف": "consumer",
    "ملازم": "employee worker",
    "تنخواہ": "wages salary",
    "عدالت": "court",
    "ایف آئی آر": "fir police information",
    "دفعہ": "section",
    "بنیادی حقوق": "fundamental rights",
}

ROMAN_URDU_MARKERS = {
    "kya",
    "hai",
    "hain",
    "mein",
    "ki",
    "ka",
    "ke",
    "saza",
    "qanoon",
    "kanoon",
    "dhoka",
    "chori",
    "qatal",
    "qatl",
    "zamanat",
    "talaq",
    "nikah",
    "khula",
    "mulazim",
    "tankhwah",
    "adalat",
    "dafa",
    "dafaa",
    "agar",
    "koi",
    "kare",
    "karta",
    "huqooq",
    "sarif",
    "saarif",
    "giraftari",
    "dhamki",
    "harasani",
    "jaali",
}

URDU_CHAR_PATTERN = re.compile(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")


@dataclass
class ProcessedQuery:
    """Normalized multilingual query payload."""

    raw_query: str
    cleaned_query: str
    normalized_query: str
    detected_language: str  # "en", "ur", "roman_ur"
    expanded_terms: list[str]
    section_hints: list[str]


def detect_language(text: str) -> str:
    """Detect whether input text is Urdu script, Roman Urdu, or English."""
    if not text:
        return "en"
    if URDU_CHAR_PATTERN.search(text):
        return "ur"

    tokens = set(re.findall(r"[a-zA-Z\-]+", text.lower()))
    roman_hits = tokens.intersection(ROMAN_URDU_MARKERS)
    if len(roman_hits) >= 2 or (len(roman_hits) == 1 and len(tokens) <= 5):
        return "roman_ur"
    # Check specific legal Roman Urdu words even in longer English-mixed queries
    strong_roman = {"saza", "qanoon", "kanoon", "dhoka", "dhokadhadi", "zamanat", "talaq", "khula", "haq mehr", "tankhwah"}
    if tokens.intersection(strong_roman):
        return "roman_ur"
    return "en"


def extract_section_hints(text: str) -> list[str]:
    """Extract explicit section/article numbers mentioned in a query."""
    patterns = [
        r"(?:section|sec\.?|article|art\.?|dafa|dafaa|دفعہ)\s*[-:]?\s*(\d+[A-Za-z]?(?:-[A-Za-z])?)",
        r"\b(\d{1,3}[A-Z])\b",
    ]
    hints: list[str] = []
    for pat in patterns:
        for match in re.findall(pat, text, flags=re.IGNORECASE):
            val = match.strip()
            if val and val not in hints:
                hints.append(val)
    return hints


def process_query(raw_query: str, language_override: str | None = None) -> ProcessedQuery:
    """Clean, detect language, extract section hints, and normalize multilingual terms."""
    cleaned = unicodedata.normalize("NFKC", (raw_query or "")).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)

    detected = (
        language_override
        if language_override in {"en", "ur", "roman_ur"}
        else detect_language(cleaned)
    )

    expanded_terms: list[str] = []
    lowered = cleaned.lower()

    # Multi-word phrases first
    for phrase, translation in ROMAN_URDU_LEXICON.items():
        if " " in phrase and phrase in lowered:
            expanded_terms.extend(translation.split())

    for token in re.findall(r"[a-zA-Z0-9\-]+", lowered):
        if token in ROMAN_URDU_LEXICON:
            expanded_terms.extend(ROMAN_URDU_LEXICON[token].split())

    for urdu_phrase, translation in URDU_SCRIPT_LEXICON.items():
        if urdu_phrase in cleaned:
            expanded_terms.extend(translation.split())

    # Deduplicate while preserving order
    seen: set[str] = set()
    unique_expansions: list[str] = []
    for term in expanded_terms:
        if term not in seen:
            seen.add(term)
            unique_expansions.append(term)

    section_hints = extract_section_hints(cleaned)
    normalized = cleaned
    if unique_expansions:
        normalized = f"{cleaned} {' '.join(unique_expansions)}"

    return ProcessedQuery(
        raw_query=raw_query,
        cleaned_query=cleaned,
        normalized_query=normalized.strip(),
        detected_language=detected,
        expanded_terms=unique_expansions,
        section_hints=section_hints,
    )
