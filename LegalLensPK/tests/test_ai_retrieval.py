"""Tests for Multilingual Query Processing, BM25, FAISS Dense, RRF, Reranking, and Gemini Error Handling."""
from __future__ import annotations

from unittest.mock import MagicMock

from app.ai.generation.gemini_service import GeminiResult, GeminiService
from app.ai.generation.rag_pipeline import LegalRAGPipeline
from app.ai.retrieval.hybrid_retriever import HybridRetriever
from app.ai.retrieval.query_processor import detect_language, process_query


def test_multilingual_query_detection_and_normalization():
    assert detect_language("What is the punishment for online fraud?") == "en"
    assert detect_language("پاکستان میں آن لائن فراڈ کی سزا کیا ہے؟") == "ur"
    assert detect_language("Pakistan mein online dhoka aur chori ki saza kya hai?") == "roman_ur"

    pq_roman = process_query("online dhoka ki saza kya hai")
    assert pq_roman.detected_language == "roman_ur"
    assert "fraud" in pq_roman.normalized_query
    assert "punishment" in pq_roman.normalized_query


def test_hybrid_retrieval_modes(app):
    retriever = HybridRetriever(index_dir=app.config["INDEX_FOLDER"])

    for mode in ("bm25_only", "dense_only", "hybrid_rrf", "hybrid_rerank"):
        out = retriever.retrieve("punishment for electronic fraud PECA section 14", mode=mode)
        assert len(out.candidates) >= 1
        assert any(
            c.act_short_title == "PECA 2016" and c.section_number == "14"
            for c in out.candidates[:5]
        )

    # Roman Urdu retrieval
    out_roman = retriever.retrieve("talaq dene ke baad 90 din ka notice qanoon", mode="hybrid_rerank")
    assert any(c.section_number == "7" for c in out_roman.candidates[:5])

    # Urdu script retrieval
    out_ur = retriever.retrieve("چوری کی سزا تعزیرات پاکستان", mode="hybrid_rerank")
    assert any(c.act_short_title == "Pakistan Penal Code (PPC)" for c in out_ur.candidates[:5])


def test_gemini_mocked_success_and_error_handling(app, client, login_as, monkeypatch):
    # 1. Mock successful Gemini response
    mock_result = GeminiResult(
        success=True,
        model_name="gemini-2.5-flash",
        simple_explanation="Under Section 14 of PECA 2016, electronic fraud carries up to 2 years imprisonment or up to Rs. 10 million fine.",
        statutory_basis="PECA 2016, Section 14.",
        citations=[
            {
                "source_index": 1,
                "act_title": "Prevention of Electronic Crimes Act, 2016",
                "section_number": "14",
                "quote": "imprisonment for a term which may extend to two years",
            }
        ],
        insufficient_evidence=False,
        confidence="high",
        latency_ms=120,
    )
    monkeypatch.setattr(GeminiService, "generate_legal_answer", MagicMock(return_value=mock_result))

    login_as("researcher@legallens.pk", "Research@12345")
    resp = client.post(
        "/chat/session/new",
        follow_redirects=False,
    )
    session_url = resp.headers["Location"]
    chat_resp = client.post(
        session_url,
        data={"question": "What is the punishment for electronic fraud under PECA Section 14?", "language": "en", "act_id": 0},
        follow_redirects=True,
    )
    assert chat_resp.status_code == 200
    assert b"PECA 2016" in chat_resp.data
    assert b"Verified Statute" in chat_resp.data

    # 2. Mock Gemini rate limit / API unavailable fallback (must NOT fabricate AI answer)
    err_result = GeminiResult(
        success=False,
        model_name="gemini-2.5-flash",
        error_code="RATE_LIMIT_OR_QUOTA",
        error_message="Gemini API rate limit or free-tier quota exceeded.",
    )
    monkeypatch.setattr(GeminiService, "generate_legal_answer", MagicMock(return_value=err_result))
    rag = LegalRAGPipeline()
    out = rag.answer_question("What is the punishment for electronic fraud under PECA Section 14?")
    assert out.validation_status == "api_unavailable"
    assert "quota exceeded" in out.answer_text
    assert len(out.citations) >= 1
