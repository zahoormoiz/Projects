"""Tests for Strict Citation Validation and Insufficient-Evidence Abstention."""
from __future__ import annotations

from unittest.mock import MagicMock

from app.ai.generation.gemini_service import GeminiResult, GeminiService
from app.ai.generation.rag_pipeline import LegalRAGPipeline
from app.ai.retrieval.hybrid_retriever import HybridRetriever
from app.ai.validation.citation_validator import CitationValidator


def test_citation_validator_rejects_hallucinated_citations(app):
    retriever = HybridRetriever(index_dir=app.config["INDEX_FOLDER"])
    out = retriever.retrieve("PECA electronic fraud section 14", mode="hybrid_rerank")
    validator = CitationValidator()

    # Mix one valid retrieved citation and one fabricated citation
    llm_cits = [
        {
            "source_index": 1,
            "act_title": "Prevention of Electronic Crimes Act, 2016",
            "section_number": out.candidates[0].section_number,
            "quote": "electronic fraud",
        },
        {
            "source_index": 99,
            "act_title": "Imaginary Cyber Law 2099",
            "section_number": "999Z",
            "quote": "fabricated penalty",
        },
    ]
    report = validator.validate(llm_cits, out.candidates)
    assert len(report.verified_citations) == 1
    assert len(report.rejected_citations) == 1
    assert report.validation_status == "partially_filtered"


def test_all_fabricated_citations_trigger_insufficient_evidence(app, monkeypatch):
    fabricated_res = GeminiResult(
        success=True,
        model_name="gemini-2.5-flash",
        simple_explanation="Fake Section 999 imposes 50 years.",
        citations=[
            {
                "source_index": 99,
                "act_title": "Non-Existent Pakistani Act 2099",
                "section_number": "999",
                "quote": "invented clause",
            }
        ],
        insufficient_evidence=False,
        confidence="high",
    )
    monkeypatch.setattr(GeminiService, "generate_legal_answer", MagicMock(return_value=fabricated_res))

    rag = LegalRAGPipeline()
    res = rag.answer_question("What is the punishment for electronic fraud under PECA Section 14?")
    assert res.is_insufficient_evidence is True
    assert res.validation_status == "rejected_insufficient"
    assert len(res.citations) == 0


def test_out_of_scope_query_abstains_without_calling_gemini(app, monkeypatch):
    spy = MagicMock()
    monkeypatch.setattr(GeminiService, "generate_legal_answer", spy)

    rag = LegalRAGPipeline()
    res = rag.answer_question("zxqvbnm extraterrestrial lunar mining tariff regulation")
    assert res.is_insufficient_evidence is True
    assert res.validation_status == "rejected_insufficient"
    spy.assert_not_called()
