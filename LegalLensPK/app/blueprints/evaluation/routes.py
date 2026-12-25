"""Evaluation Blueprint: Benchmark Question Management, 4-Experiment Runner, and Dashboard."""
from __future__ import annotations

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user

from app.ai.evaluation.evaluator import run_retrieval_experiments, summarize_experiment_results
from app.extensions import db
from app.forms.admin_forms import EvaluationQuestionForm
from app.models.administration import EvaluationQuestion, EvaluationResult
from app.models.legal_documents import LegalAct, LegalSection
from app.services.audit_service import record_audit_log
from app.services.auth_service import roles_required

evaluation_bp = Blueprint("evaluation", __name__, url_prefix="/evaluation")


@evaluation_bp.route("/")
@roles_required("reviewer", "administrator")
def dashboard():
    lang_filter = (request.args.get("language") or "").strip()
    q_type = (request.args.get("question_type") or "").strip()
    page = request.args.get("page", 1, type=int)

    q_query = EvaluationQuestion.query
    if lang_filter:
        q_query = q_query.filter_by(language=lang_filter)
    if q_type:
        q_query = q_query.filter_by(question_type=q_type)

    pagination = q_query.order_by(EvaluationQuestion.id.asc()).paginate(
        page=page, per_page=20, error_out=False
    )

    summary = summarize_experiment_results()
    total_questions = EvaluationQuestion.query.count()
    lang_counts = {
        "en": EvaluationQuestion.query.filter_by(language="en").count(),
        "ur": EvaluationQuestion.query.filter_by(language="ur").count(),
        "roman_ur": EvaluationQuestion.query.filter_by(language="roman_ur").count(),
    }
    unanswerable_count = EvaluationQuestion.query.filter_by(is_answerable=False).count()

    form = EvaluationQuestionForm()
    acts = LegalAct.query.order_by(LegalAct.short_title.asc()).all()
    sections = LegalSection.query.join(LegalAct).order_by(LegalAct.short_title.asc(), LegalSection.sort_order.asc()).limit(150).all()
    form.expected_act_id.choices = [(0, "None (Unanswerable)")] + [(a.id, a.short_title) for a in acts]
    form.expected_section_id.choices = [(0, "None")] + [
        (s.id, f"{s.act.short_title} Sec {s.section_number}") for s in sections
    ]

    return render_template(
        "evaluation/dashboard.html",
        summary=summary,
        pagination=pagination,
        questions=pagination.items,
        total_questions=total_questions,
        lang_counts=lang_counts,
        unanswerable_count=unanswerable_count,
        form=form,
        filters={"language": lang_filter, "question_type": q_type},
    )


@evaluation_bp.route("/questions/create", methods=["POST"])
@roles_required("reviewer", "administrator")
def create_question():
    form = EvaluationQuestionForm()
    acts = LegalAct.query.all()
    sections = LegalSection.query.all()
    form.expected_act_id.choices = [(0, "None")] + [(a.id, a.short_title) for a in acts]
    form.expected_section_id.choices = [(0, "None")] + [(s.id, s.section_number) for s in sections]

    if form.validate_on_submit():
        act_id = form.expected_act_id.data if form.expected_act_id.data else None
        sec_id = form.expected_section_id.data if form.expected_section_id.data else None
        act_obj = LegalAct.query.get(act_id) if act_id else None
        sec_obj = LegalSection.query.get(sec_id) if sec_id else None
        q = EvaluationQuestion(
            question_text=form.question_text.data.strip(),
            language=form.language.data,
            question_type=form.question_type.data,
            expected_act_id=act_id,
            expected_section_id=sec_id,
            expected_act_title=act_obj.title if act_obj else None,
            expected_section_number=sec_obj.section_number if sec_obj else None,
            expected_evidence=(form.expected_evidence.data or "").strip() or None,
            is_answerable=form.is_answerable.data,
            difficulty=form.difficulty.data,
            reviewer_status=form.reviewer_status.data,
        )
        db.session.add(q)
        db.session.commit()
        flash("Evaluation benchmark question added.", "success")
    else:
        flash("Invalid evaluation question fields.", "danger")
    return redirect(url_for("evaluation.dashboard"))


@evaluation_bp.route("/questions/<int:question_id>/review", methods=["POST"])
@roles_required("reviewer", "administrator")
def review_question(question_id: int):
    q = EvaluationQuestion.query.get_or_404(question_id)
    new_status = request.form.get("reviewer_status", "approved")
    if new_status in {"pending", "approved", "needs_revision"}:
        q.reviewer_status = new_status
        db.session.commit()
        flash("Question review status updated.", "success")
    return redirect(url_for("evaluation.dashboard"))


@evaluation_bp.route("/questions/<int:question_id>/delete", methods=["POST"])
@roles_required("administrator")
def delete_question(question_id: int):
    q = EvaluationQuestion.query.get_or_404(question_id)
    db.session.delete(q)
    db.session.commit()
    flash("Evaluation question deleted.", "info")
    return redirect(url_for("evaluation.dashboard"))


@evaluation_bp.route("/run", methods=["POST"])
@roles_required("reviewer", "administrator")
def run_experiments():
    limit = request.form.get("limit", type=int) or None
    out = run_retrieval_experiments(limit=limit, reviewer_id=current_user.id)
    record_audit_log(
        "evaluation_experiments_run",
        "EvaluationResult",
        out["batch_id"],
        user_id=current_user.id,
        details={"question_count": out["question_count"]},
        commit=True,
    )
    flash(
        f"Executed 4 retrieval experiments over {out['question_count']} benchmark questions (Batch {out['batch_id']}).",
        "success",
    )
    return redirect(url_for("evaluation.dashboard"))
