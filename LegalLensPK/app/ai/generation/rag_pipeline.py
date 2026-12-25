"""End-to-end Evidence-Grounded RAG Pipeline for LegalLens PK."""
from __future__ import annotations

import time
from dataclasses import dataclass, field

from flask import current_app

from app.ai.generation.gemini_service import GeminiService
from app.ai.retrieval.bm25_retriever import RetrievalCandidate
from app.ai.retrieval.hybrid_retriever import HybridRetriever
from app.ai.validation.citation_validator import CitationValidator, VerifiedCitation
from app.extensions import db
from app.models.ai_retrieval import RetrievalLog
from app.models.chat import AIResponse, AnswerCitation, ChatMessage, ChatSession

INSUFFICIENT_EVIDENCE_MESSAGES = {
    "en": (
        "Insufficient verified legal evidence was found in the current LegalLens PK corpus to "
        "answer this question reliably. LegalLens PK only covers a curated set of Pakistani "
        "statutes and will not guess or fabricate legal provisions. Please consult an advocate "
        "or refine your query with the relevant Act or section."
    ),
    "ur": (
        "موجودہ لیگل لینز پی کے قانونی ذخیرے میں اس سوال کا مستند جواب دینے کے لیے ناکافی شواہد "
        "موجود ہیں۔ سسٹم خود سے کوئی دفعہ یا سزا گھڑ کر نہیں بتا سکتا۔ براہِ کرم کسی مستند وکیل "
        "سے رجوع کریں یا متعلقہ قانون کا نام واضح کریں۔"
    ),
    "roman_ur": (
        "LegalLens PK ke mojooda verified qanooni database mein is sawal ka reliable jawab dene ke "
        "liye kaafi saboot mojood nahi hain. System apni taraf se koi dafa ya saza nahi bana sakta. "
        "Barah-e-karam kisi mustanad wakeel se mashwara karein ya mutaliqa Act ka naam likhein."
    ),
}

DISCLAIMER_TEXT = (
    "Legal Information Disclaimer: LegalLens PK is an AI-assisted legal research tool, not a "
    "qualified lawyer or binding legal advice."
)


@dataclass
class RAGPipelineResult:
    """Complete output of running a legal question through retrieval, Gemini, and validation."""

    question: str
    detected_language: str
    normalized_query: str
    answer_text: str
    plain_explanation: str
    legal_basis_summary: str
    is_insufficient_evidence: bool
    confidence_label: str
    validation_status: str
    model_name: str
    citations: list[VerifiedCitation] = field(default_factory=list)
    retrieved_candidates: list[RetrievalCandidate] = field(default_factory=list)
    latency_ms: int = 0
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    error_message: str | None = None


class LegalRAGPipeline:
    """Coordinates query processing, hybrid retrieval, reranking, Gemini RAG, and validation."""

    def __init__(
        self,
        retriever: HybridRetriever | None = None,
        gemini_service: GeminiService | None = None,
        validator: CitationValidator | None = None,
    ) -> None:
        self.retriever = retriever or HybridRetriever()
        self.gemini = gemini_service or GeminiService()
        self.validator = validator or CitationValidator()

    def answer_question(
        self,
        question: str,
        language_preference: str | None = None,
        act_id: int | None = None,
        user_id: int | None = None,
        chat_session: ChatSession | None = None,
    ) -> RAGPipelineResult:
        start = time.perf_counter()
        lang_override = language_preference if language_preference in {"en", "ur", "roman_ur"} else None

        retrieval_out = self.retriever.retrieve(
            query=question,
            mode="hybrid_rerank",
            language_override=lang_override,
            act_id=act_id,
        )
        pq = retrieval_out.processed_query
        target_lang = lang_override or pq.detected_language
        candidates = retrieval_out.candidates

        try:
            min_score = float(current_app.config.get("MIN_EVIDENCE_SCORE", 0.15))
        except RuntimeError:
            min_score = 0.15

        top_cand = candidates[0] if candidates else None
        top_score = top_cand.final_score if top_cand else 0.0

        # Guardrail 1: If no candidates or evidence falls below threshold, abstain safely.
        weak_evidence = (
            top_cand is None
            or (top_score < min_score)
            or (top_score < 0.28 and top_cand.dense_score < 0.15 and top_cand.bm25_score < 5.5)
        )
        if weak_evidence:
            insufficient_msg = INSUFFICIENT_EVIDENCE_MESSAGES.get(
                target_lang, INSUFFICIENT_EVIDENCE_MESSAGES["en"]
            )
            result = RAGPipelineResult(
                question=question,
                detected_language=pq.detected_language,
                normalized_query=pq.normalized_query,
                answer_text=insufficient_msg,
                plain_explanation=insufficient_msg,
                legal_basis_summary="No verified statutory sections met the evidence threshold.",
                is_insufficient_evidence=True,
                confidence_label="insufficient",
                validation_status="rejected_insufficient",
                model_name=self.gemini.model_name,
                citations=[],
                retrieved_candidates=candidates,
                latency_ms=int((time.perf_counter() - start) * 1000),
            )
            self._persist_chat_and_log(
                result, retrieval_out, user_id=user_id, chat_session=chat_session
            )
            return result

        # Call Gemini with ONLY retrieved legal evidence
        evidence_payload = [
            {
                "act_title": c.act_title,
                "section_number": c.section_number,
                "section_title": c.section_title,
                "jurisdiction_name": c.jurisdiction_name,
                "source_url": c.source_url,
                "chunk_text": c.chunk_text,
            }
            for c in candidates
        ]
        gemini_res = self.gemini.generate_legal_answer(
            question=pq.cleaned_query,
            evidence_blocks=evidence_payload,
            target_language=target_lang,
        )

        if not gemini_res.success:
            # Graceful fallback when Gemini key is absent or quota/network error occurs:
            # NEVER fabricate an AI answer; surface retrieved statutory passages transparently.
            top_refs = ", ".join(
                f"{c.act_short_title} Section {c.section_number}" for c in candidates[:3]
            )
            fallback_msg = (
                f"{gemini_res.error_message}\n\n"
                f"Verified Statutory Provisions Found ({len(candidates)} passages): {top_refs}. "
                "Please review the attached citation cards below to read the exact official statutory text."
            )
            report = self.validator.validate([], candidates[:3])
            result = RAGPipelineResult(
                question=question,
                detected_language=pq.detected_language,
                normalized_query=pq.normalized_query,
                answer_text=fallback_msg,
                plain_explanation=fallback_msg,
                legal_basis_summary=f"Retrieved {len(report.verified_citations)} verified statutory sections.",
                is_insufficient_evidence=False,
                confidence_label="medium",
                validation_status="api_unavailable",
                model_name=gemini_res.model_name,
                citations=report.verified_citations,
                retrieved_candidates=candidates,
                latency_ms=int((time.perf_counter() - start) * 1000),
                error_message=gemini_res.error_message,
            )
            self._persist_chat_and_log(
                result, retrieval_out, user_id=user_id, chat_session=chat_session
            )
            return result

        # Gemini succeeded — now strictly validate citations & abstention
        if gemini_res.insufficient_evidence:
            insufficient_msg = gemini_res.simple_explanation or INSUFFICIENT_EVIDENCE_MESSAGES.get(
                target_lang, INSUFFICIENT_EVIDENCE_MESSAGES["en"]
            )
            result = RAGPipelineResult(
                question=question,
                detected_language=pq.detected_language,
                normalized_query=pq.normalized_query,
                answer_text=insufficient_msg,
                plain_explanation=insufficient_msg,
                legal_basis_summary="Insufficient supporting statutory evidence.",
                is_insufficient_evidence=True,
                confidence_label="insufficient",
                validation_status="rejected_insufficient",
                model_name=gemini_res.model_name,
                citations=[],
                retrieved_candidates=candidates,
                latency_ms=int((time.perf_counter() - start) * 1000),
                prompt_tokens=gemini_res.prompt_tokens,
                completion_tokens=gemini_res.completion_tokens,
            )
            self._persist_chat_and_log(
                result, retrieval_out, user_id=user_id, chat_session=chat_session
            )
            return result

        report = self.validator.validate(gemini_res.citations, candidates)
        if report.validation_status == "rejected_insufficient" or not report.verified_citations:
            insufficient_msg = INSUFFICIENT_EVIDENCE_MESSAGES.get(
                target_lang, INSUFFICIENT_EVIDENCE_MESSAGES["en"]
            )
            result = RAGPipelineResult(
                question=question,
                detected_language=pq.detected_language,
                normalized_query=pq.normalized_query,
                answer_text=insufficient_msg,
                plain_explanation=insufficient_msg,
                legal_basis_summary="Generated citations failed statutory verification.",
                is_insufficient_evidence=True,
                confidence_label="insufficient",
                validation_status="rejected_insufficient",
                model_name=gemini_res.model_name,
                citations=[],
                retrieved_candidates=candidates,
                latency_ms=int((time.perf_counter() - start) * 1000),
                prompt_tokens=gemini_res.prompt_tokens,
                completion_tokens=gemini_res.completion_tokens,
                error_message="Unverified citations were rejected by CitationValidator.",
            )
            self._persist_chat_and_log(
                result, retrieval_out, user_id=user_id, chat_session=chat_session
            )
            return result

        result = RAGPipelineResult(
            question=question,
            detected_language=pq.detected_language,
            normalized_query=pq.normalized_query,
            answer_text=gemini_res.simple_explanation,
            plain_explanation=gemini_res.simple_explanation,
            legal_basis_summary=gemini_res.statutory_basis,
            is_insufficient_evidence=False,
            confidence_label=gemini_res.confidence,
            validation_status=report.validation_status,
            model_name=gemini_res.model_name,
            citations=report.verified_citations,
            retrieved_candidates=candidates,
            latency_ms=int((time.perf_counter() - start) * 1000),
            prompt_tokens=gemini_res.prompt_tokens,
            completion_tokens=gemini_res.completion_tokens,
        )
        self._persist_chat_and_log(
            result, retrieval_out, user_id=user_id, chat_session=chat_session
        )
        return result

    def _persist_chat_and_log(
        self,
        result: RAGPipelineResult,
        retrieval_out,
        user_id: int | None,
        chat_session: ChatSession | None,
    ) -> None:
        user_msg = None
        if chat_session is not None:
            user_msg = ChatMessage(
                session_id=chat_session.id,
                role="user",
                content=result.question,
                detected_language=result.detected_language,
                normalized_content=result.normalized_query,
            )
            db.session.add(user_msg)
            db.session.flush()

            assistant_msg = ChatMessage(
                session_id=chat_session.id,
                role="assistant",
                content=result.answer_text,
                detected_language=result.detected_language,
            )
            db.session.add(assistant_msg)
            db.session.flush()

            ai_resp = AIResponse(
                message_id=assistant_msg.id,
                model_name=result.model_name,
                answer_text=result.answer_text,
                plain_explanation=result.plain_explanation,
                legal_basis_summary=result.legal_basis_summary,
                confidence_label=result.confidence_label,
                is_insufficient_evidence=result.is_insufficient_evidence,
                validation_status=result.validation_status,
                prompt_tokens=result.prompt_tokens,
                completion_tokens=result.completion_tokens,
                latency_ms=result.latency_ms,
                error_message=result.error_message,
            )
            db.session.add(ai_resp)
            db.session.flush()

            for cit in result.citations:
                db.session.add(
                    AnswerCitation(
                        ai_response_id=ai_resp.id,
                        act_id=cit.act_id,
                        section_id=cit.section_id,
                        chunk_id=cit.chunk_id,
                        cited_act_title=cit.cited_act_title,
                        cited_section_number=cit.cited_section_number,
                        excerpt=cit.excerpt,
                        source_url=cit.source_url,
                        relevance_score=cit.relevance_score,
                        is_verified=cit.is_verified,
                        validation_note=cit.validation_note,
                    )
                )

            if chat_session.title == "New Legal Research Chat":
                chat_session.title = result.question[:80]

        log_entry = RetrievalLog(
            user_id=user_id,
            chat_message_id=user_msg.id if user_msg else None,
            raw_query=result.question,
            normalized_query=result.normalized_query,
            detected_language=result.detected_language,
            retrieval_mode=retrieval_out.mode,
            bm25_hits=retrieval_out.bm25_count,
            dense_hits=retrieval_out.dense_count,
            final_hits=len(retrieval_out.candidates),
            top_score=float(retrieval_out.candidates[0].final_score)
            if retrieval_out.candidates
            else 0.0,
            latency_ms=retrieval_out.latency_ms,
        )
        db.session.add(log_entry)
        db.session.commit()
