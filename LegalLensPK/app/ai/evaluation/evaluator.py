"""Comparative Retrieval Experiment Runner (BM25, Dense, Hybrid RRF, Hybrid + Reranker)."""
from __future__ import annotations

import json
import uuid
from collections import defaultdict

from flask import current_app

from app.ai.evaluation.metrics import mean_reciprocal_rank, ndcg_at_k, recall_at_k
from app.ai.retrieval.hybrid_retriever import HybridRetriever
from app.extensions import db
from app.models.administration import EvaluationQuestion, EvaluationResult

EXPERIMENTS = [
    ("bm25_only", "BM25 Keyword Only"),
    ("dense_only", "Dense Vector Only"),
    ("hybrid_rrf", "Hybrid (BM25 + Dense RRF)"),
    ("hybrid_rerank", "Hybrid + Cross-Encoder Reranking"),
]


def run_retrieval_experiments(
    limit: int | None = None,
    reviewer_id: int | None = None,
) -> dict:
    """Execute all 4 retrieval modes against stored EvaluationQuestions and persist results."""
    batch_id = f"batch-{uuid.uuid4().hex[:10]}"
    query = EvaluationQuestion.query.order_by(EvaluationQuestion.id.asc())
    if limit:
        questions = query.limit(limit).all()
    else:
        questions = query.all()

    if not questions:
        return {"batch_id": batch_id, "question_count": 0, "summary": {}}

    try:
        index_dir = current_app.config.get("INDEX_FOLDER")
        min_score = float(current_app.config.get("MIN_EVIDENCE_SCORE", 0.15))
    except RuntimeError:
        index_dir = None
        min_score = 0.15

    retriever = HybridRetriever(index_dir=index_dir)
    retriever.bm25.load_or_build()
    retriever.dense.load_or_build()

    agg = defaultdict(list)

    for exp_key, _exp_label in EXPERIMENTS:
        for q in questions:
            out = retriever.retrieve(
                query=q.question_text,
                mode=exp_key,
                language_override=q.language if q.language in {"en", "ur", "roman_ur"} else None,
                final_top_k=10,
            )
            retrieved_sec_ids = [c.section_id for c in out.candidates]
            top_score = out.candidates[0].final_score if out.candidates else 0.0

            if q.is_answerable:
                r5 = recall_at_k(retrieved_sec_ids, q.expected_section_id, 5)
                r10 = recall_at_k(retrieved_sec_ids, q.expected_section_id, 10)
                mrr_val = mean_reciprocal_rank(retrieved_sec_ids, q.expected_section_id)
                ndcg5 = ndcg_at_k(retrieved_sec_ids, q.expected_section_id, 5)
                cit_acc = 1.0 if (q.expected_section_id in retrieved_sec_ids[:5]) else 0.0
                grounded = 1.0 if r5 > 0 else (0.5 if r10 > 0 else 0.0)
                abstention_ok = None
            else:
                r5 = 0.0
                r10 = 0.0
                mrr_val = 0.0
                ndcg5 = 0.0
                cit_acc = None
                grounded = None
                top_c = out.candidates[0] if out.candidates else None
                if top_c is None:
                    abstention_ok = True
                elif exp_key == "bm25_only":
                    abstention_ok = top_c.bm25_score < 3.5
                elif exp_key == "dense_only":
                    abstention_ok = top_c.dense_score < 0.30
                elif exp_key == "hybrid_rrf":
                    abstention_ok = top_c.bm25_score < 3.5 and top_c.dense_score < 0.30
                else:
                    abstention_ok = top_score < min_score or (
                        top_c.bm25_score < 3.5 and top_c.dense_score < 0.30 and top_score < 0.32
                    )

            res = EvaluationResult(
                question_id=q.id,
                experiment_name=exp_key,
                run_batch_id=batch_id,
                recall_at_5=r5,
                recall_at_10=r10,
                mrr=mrr_val,
                ndcg_at_5=ndcg5,
                citation_accuracy=cit_acc,
                groundedness_score=grounded,
                abstention_correct=abstention_ok,
                latency_ms=out.latency_ms,
                retrieved_sections_json=json.dumps(
                    [
                        {
                            "section_id": c.section_id,
                            "act": c.act_short_title,
                            "section": c.section_number,
                            "score": round(c.final_score, 4),
                        }
                        for c in out.candidates[:5]
                    ]
                ),
                reviewer_id=reviewer_id,
            )
            db.session.add(res)
            agg[exp_key].append(res)

    db.session.commit()
    return {
        "batch_id": batch_id,
        "question_count": len(questions),
        "summary": summarize_experiment_results(batch_id=batch_id),
    }


def summarize_experiment_results(batch_id: str | None = None) -> dict[str, dict]:
    """Aggregate evaluation metrics by experiment from persisted EvaluationResult rows."""
    if batch_id is None:
        latest = EvaluationResult.query.order_by(EvaluationResult.id.desc()).first()
        if not latest:
            return {}
        batch_id = latest.run_batch_id

    rows = (
        EvaluationResult.query.filter_by(run_batch_id=batch_id)
        .join(EvaluationQuestion)
        .all()
    )
    grouped: dict[str, list[EvaluationResult]] = defaultdict(list)
    for r in rows:
        grouped[r.experiment_name].append(r)

    summary: dict[str, dict] = {}
    for exp_key, exp_label in EXPERIMENTS:
        items = grouped.get(exp_key, [])
        if not items:
            continue
        answerable = [i for i in items if i.question.is_answerable]
        unanswerable = [i for i in items if not i.question.is_answerable]

        def _avg(vals: list[float]) -> float:
            return round(sum(vals) / len(vals), 4) if vals else 0.0

        by_lang = {}
        for lang in ("en", "ur", "roman_ur"):
            lang_items = [i for i in answerable if i.question.language == lang]
            by_lang[lang] = {
                "count": len(lang_items),
                "recall_at_5": _avg([i.recall_at_5 for i in lang_items]),
                "mrr": _avg([i.mrr for i in lang_items]),
            }

        summary[exp_key] = {
            "label": exp_label,
            "batch_id": batch_id,
            "total": len(items),
            "answerable_count": len(answerable),
            "unanswerable_count": len(unanswerable),
            "recall_at_5": _avg([i.recall_at_5 for i in answerable]),
            "recall_at_10": _avg([i.recall_at_10 for i in answerable]),
            "mrr": _avg([i.mrr for i in answerable]),
            "ndcg_at_5": _avg([i.ndcg_at_5 for i in answerable]),
            "citation_accuracy": _avg(
                [i.citation_accuracy for i in answerable if i.citation_accuracy is not None]
            ),
            "groundedness": _avg(
                [i.groundedness_score for i in answerable if i.groundedness_score is not None]
            ),
            "abstention_accuracy": _avg(
                [1.0 if i.abstention_correct else 0.0 for i in unanswerable if i.abstention_correct is not None]
            ),
            "avg_latency_ms": round(_avg([float(i.latency_ms) for i in items]), 1),
            "by_language": by_lang,
        }
    return summary
