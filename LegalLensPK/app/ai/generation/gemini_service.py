"""Dedicated Gemini Developer API service module using the official google-genai SDK."""
from __future__ import annotations

import json
import logging
import os
import re
import time
from dataclasses import dataclass, field

from flask import current_app

logger = logging.getLogger(__name__)

SYSTEM_INSTRUCTION = """You are LegalLens PK, an AI-powered Pakistani legal research and information assistant.
Strict Rules:
1. Answer ONLY using the provided retrieved Pakistani legal passages (or uploaded document excerpts).
2. NEVER invent Acts, sections, subsections, penalties, fines, imprisonment terms, or court judgments.
3. Clearly separate the Plain-Language Explanation from the Statutory Basis.
4. Cite ONLY sources present in the prompt using [Source N] and exact Act Title and Section Number.
5. If the provided passages do not contain sufficient evidence to reliably answer the question, state clearly that there is insufficient evidence in the available legal corpus and set insufficient_evidence=true.
6. Respond in the user's requested or detected language: English ('en'), Urdu script ('ur'), or Roman Urdu ('roman_ur').
7. Do not act as a substitute for a qualified advocate or provide binding legal advice.

Return a valid JSON object with keys:
- "simple_explanation": string (clear explanation in the requested language)
- "statutory_basis": string (concise summary of the relevant statutory provisions)
- "citations": list of objects {"source_index": int, "act_title": string, "section_number": string, "quote": string}
- "insufficient_evidence": boolean
- "confidence": "high" | "medium" | "insufficient"
"""


@dataclass
class GeminiResult:
    """Structured result from Gemini API or graceful error fallback."""

    success: bool
    model_name: str
    simple_explanation: str = ""
    statutory_basis: str = ""
    citations: list[dict] = field(default_factory=list)
    insufficient_evidence: bool = False
    confidence: str = "insufficient"
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    latency_ms: int = 0
    error_code: str | None = None
    error_message: str | None = None


class GeminiService:
    """Wraps Google GenAI SDK with retries, quota/rate-limit handling, and safe logging."""

    def __init__(
        self,
        api_key: str | None = None,
        model_name: str | None = None,
        timeout_seconds: int | None = None,
        max_retries: int | None = None,
    ) -> None:
        self.api_key = (
            api_key
            if api_key is not None
            else self._cfg("GEMINI_API_KEY", os.environ.get("GEMINI_API_KEY", ""))
        ).strip()
        self.model_name = (
            model_name
            if model_name is not None
            else self._cfg("GEMINI_MODEL", os.environ.get("GEMINI_MODEL", "gemini-2.5-flash"))
        ).strip() or "gemini-2.5-flash"
        self.timeout_seconds = int(
            timeout_seconds
            if timeout_seconds is not None
            else self._cfg("GEMINI_TIMEOUT_SECONDS", 30)
        )
        self.max_retries = int(
            max_retries if max_retries is not None else self._cfg("GEMINI_MAX_RETRIES", 2)
        )

    @staticmethod
    def _cfg(key: str, default):
        try:
            return current_app.config.get(key, default)
        except RuntimeError:
            return default

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key and not self.api_key.startswith("your-"))

    def _build_client(self):
        from google import genai
        from google.genai import types

        http_options = types.HttpOptions(timeout=self.timeout_seconds * 1000)
        return genai.Client(api_key=self.api_key, http_options=http_options)

    def generate_legal_answer(
        self,
        question: str,
        evidence_blocks: list[dict],
        target_language: str = "en",
    ) -> GeminiResult:
        """Generate an evidence-grounded legal answer from retrieved statutory passages."""
        if not self.is_configured:
            return GeminiResult(
                success=False,
                model_name=self.model_name,
                error_code="NOT_CONFIGURED",
                error_message=(
                    "Gemini API key is not configured. Showing verified statutory passages retrieved "
                    "locally without AI synthesis."
                ),
            )

        lang_label = {
            "en": "English",
            "ur": "Urdu (اردو script)",
            "roman_ur": "Roman Urdu (Urdu written in Latin script)",
        }.get(target_language, "English")

        context_lines = []
        for idx, item in enumerate(evidence_blocks, start=1):
            context_lines.append(
                f"[Source {idx}] Act: {item['act_title']} | Section: {item['section_number']} "
                f"({item['section_title']}) | Jurisdiction: {item.get('jurisdiction_name', 'Federal')}\n"
                f"Source URL: {item.get('source_url', '')}\n"
                f"Text: {item['chunk_text']}\n"
            )
        evidence_text = "\n---\n".join(context_lines)

        user_prompt = (
            f"Target Response Language: {lang_label}\n"
            f"User Question: {question}\n\n"
            f"Retrieved Pakistani Legal Evidence:\n{evidence_text}\n\n"
            "Respond strictly in JSON matching the system instructions."
        )

        return self._call_with_retry(user_prompt, system_instruction=SYSTEM_INSTRUCTION)

    def generate_document_summary(self, document_title: str, extracted_text: str) -> GeminiResult:
        """Summarize a user-uploaded legal document using Gemini."""
        if not self.is_configured:
            return GeminiResult(
                success=False,
                model_name=self.model_name,
                error_code="NOT_CONFIGURED",
                error_message="Gemini API key is not configured; generated local structural summary instead.",
            )

        sys_prompt = (
            "You are LegalLens PK Document Analyst. Summarize the uploaded Pakistani legal document "
            "accurately using ONLY the supplied text. Do not invent clauses or legal effects. "
            'Return JSON: {"simple_explanation": "executive summary", "statutory_basis": "key clauses & legal notes", '
            '"citations": [], "insufficient_evidence": false, "confidence": "medium"}.'
        )
        truncated = extracted_text[:24000]
        prompt = f"Document Title: {document_title}\n\nDocument Text:\n{truncated}"
        return self._call_with_retry(prompt, system_instruction=sys_prompt)

    def generate_document_qa(
        self, document_title: str, question: str, relevant_pages: list[dict]
    ) -> GeminiResult:
        """Answer a question strictly from a user's uploaded PDF passages."""
        if not self.is_configured:
            return GeminiResult(
                success=False,
                model_name=self.model_name,
                error_code="NOT_CONFIGURED",
                error_message="Gemini API key is not configured; showing matching document excerpts.",
            )

        sys_prompt = (
            "You are LegalLens PK Document Q&A assistant. Answer the user's question strictly from the "
            "provided uploaded document pages. Cite page numbers like [Page N]. If the pages do not "
            "contain the answer, set insufficient_evidence=true. "
            'Return JSON: {"simple_explanation": "...", "statutory_basis": "page references", '
            '"citations": [{"source_index": 1, "act_title": "Uploaded Document", "section_number": "Page N", "quote": "..."}], '
            '"insufficient_evidence": false, "confidence": "medium"}.'
        )
        page_ctx = "\n\n".join(
            f"[Page {p['page_number']}]\n{p['text']}" for p in relevant_pages
        )
        prompt = f"Document: {document_title}\nQuestion: {question}\n\nExcerpts:\n{page_ctx}"
        return self._call_with_retry(prompt, system_instruction=sys_prompt)

    def _call_with_retry(self, user_prompt: str, system_instruction: str) -> GeminiResult:
        from google.genai import types

        start = time.perf_counter()
        last_error_code = "API_ERROR"
        last_error_msg = "Gemini API request failed."

        for attempt in range(self.max_retries + 1):
            try:
                client = self._build_client()
                response = client.models.generate_content(
                    model=self.model_name,
                    contents=user_prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=system_instruction,
                        temperature=0.1,
                        response_mime_type="application/json",
                    ),
                )
                latency_ms = int((time.perf_counter() - start) * 1000)
                raw_text = (getattr(response, "text", None) or "").strip()
                parsed = self._parse_json_payload(raw_text)

                usage = getattr(response, "usage_metadata", None)
                prompt_tokens = getattr(usage, "prompt_token_count", None) if usage else None
                completion_tokens = (
                    getattr(usage, "candidates_token_count", None) if usage else None
                )

                return GeminiResult(
                    success=True,
                    model_name=self.model_name,
                    simple_explanation=parsed.get("simple_explanation", raw_text),
                    statutory_basis=parsed.get("statutory_basis", ""),
                    citations=parsed.get("citations", []) or [],
                    insufficient_evidence=bool(parsed.get("insufficient_evidence", False)),
                    confidence=str(parsed.get("confidence", "medium")),
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    latency_ms=latency_ms,
                )
            except Exception as exc:
                err_str = str(exc)
                lower = err_str.lower()
                if "429" in lower or "rate" in lower or "resource_exhausted" in lower:
                    last_error_code = "RATE_LIMIT_OR_QUOTA"
                    last_error_msg = (
                        "Gemini API rate limit or free-tier quota exceeded. "
                        "Please try again shortly or browse the retrieved statutory sections below."
                    )
                elif "timeout" in lower or "timed out" in lower or "deadline" in lower:
                    last_error_code = "TIMEOUT"
                    last_error_msg = "Gemini API request timed out before completion."
                elif "api_key" in lower or "401" in lower or "403" in lower or "permission" in lower:
                    last_error_code = "AUTH_ERROR"
                    last_error_msg = "Gemini API authentication failed. Verify GEMINI_API_KEY."
                    break
                else:
                    last_error_code = "API_ERROR"
                    last_error_msg = f"Gemini service error ({exc.__class__.__name__})."

                logger.warning(
                    "Gemini call attempt %d/%d failed [%s]: %s",
                    attempt + 1,
                    self.max_retries + 1,
                    last_error_code,
                    exc.__class__.__name__,
                )
                if attempt < self.max_retries:
                    backoff = min(4.0, 0.75 * (2**attempt))
                    time.sleep(backoff)

        latency_ms = int((time.perf_counter() - start) * 1000)
        return GeminiResult(
            success=False,
            model_name=self.model_name,
            latency_ms=latency_ms,
            error_code=last_error_code,
            error_message=last_error_msg,
        )

    @staticmethod
    def _parse_json_payload(raw_text: str) -> dict:
        if not raw_text:
            return {}
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_text.strip(), flags=re.MULTILINE)
        try:
            data = json.loads(cleaned)
            if isinstance(data, dict):
                return data
        except json.JSONDecodeError:
            pass
        match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if match:
            try:
                data = json.loads(match.group(0))
                if isinstance(data, dict):
                    return data
            except json.JSONDecodeError:
                pass
        return {"simple_explanation": raw_text, "citations": [], "insufficient_evidence": False}
