"""Chatbot Blueprint: AI Legal Chat workspace, session management, RAG answers, and feedback."""
from __future__ import annotations

from flask import Blueprint, abort, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.ai.generation.rag_pipeline import LegalRAGPipeline
from app.extensions import db
from app.forms.chat_forms import AnswerFeedbackForm, ChatQuestionForm
from app.models.chat import AIResponse, AnswerFeedback, ChatSession
from app.models.legal_documents import LegalAct
from app.models.research import ResearchFolder

chatbot_bp = Blueprint("chatbot", __name__, url_prefix="/chat")


@chatbot_bp.route("/", methods=["GET", "POST"])
@login_required
def index():
    sessions = (
        ChatSession.query.filter_by(user_id=current_user.id)
        .order_by(ChatSession.updated_at.desc())
        .all()
    )
    active_session = sessions[0] if sessions else None
    if active_session is None:
        active_session = ChatSession(
            user_id=current_user.id,
            title="New Legal Research Chat",
            language_preference=current_user.preferred_language or "auto",
        )
        db.session.add(active_session)
        db.session.commit()
        sessions = [active_session]

    return redirect(url_for("chatbot.session_view", session_id=active_session.id))


@chatbot_bp.route("/session/new", methods=["POST"])
@login_required
def new_session():
    session_obj = ChatSession(
        user_id=current_user.id,
        title="New Legal Research Chat",
        language_preference=current_user.preferred_language or "auto",
    )
    db.session.add(session_obj)
    db.session.commit()
    return redirect(url_for("chatbot.session_view", session_id=session_obj.id))


@chatbot_bp.route("/session/<int:session_id>", methods=["GET", "POST"])
@login_required
def session_view(session_id: int):
    chat_session = ChatSession.query.get_or_404(session_id)
    if chat_session.user_id != current_user.id:
        abort(403)

    form = ChatQuestionForm()
    acts = LegalAct.query.filter_by(is_published=True).order_by(LegalAct.short_title.asc()).all()
    form.act_id.choices = [(0, "All Verified Pakistani Statutes")] + [
        (a.id, f"{a.short_title} ({a.year})") for a in acts
    ]

    if form.validate_on_submit():
        selected_act_id = form.act_id.data if form.act_id.data and form.act_id.data > 0 else None
        pipeline = LegalRAGPipeline()
        pipeline.answer_question(
            question=form.question.data.strip(),
            language_preference=form.language.data,
            act_id=selected_act_id,
            user_id=current_user.id,
            chat_session=chat_session,
        )
        return redirect(url_for("chatbot.session_view", session_id=chat_session.id))

    sessions = (
        ChatSession.query.filter_by(user_id=current_user.id)
        .order_by(ChatSession.updated_at.desc())
        .all()
    )
    folders = (
        ResearchFolder.query.filter_by(user_id=current_user.id)
        .order_by(ResearchFolder.name.asc())
        .all()
    )
    feedback_form = AnswerFeedbackForm()

    return render_template(
        "chatbot/chat.html",
        chat_session=chat_session,
        sessions=sessions,
        messages=chat_session.messages,
        form=form,
        feedback_form=feedback_form,
        folders=folders,
    )


@chatbot_bp.route("/session/<int:session_id>/delete", methods=["POST"])
@login_required
def delete_session(session_id: int):
    chat_session = ChatSession.query.get_or_404(session_id)
    if chat_session.user_id != current_user.id:
        abort(403)
    db.session.delete(chat_session)
    db.session.commit()
    flash("Chat session deleted.", "info")
    return redirect(url_for("chatbot.index"))


@chatbot_bp.route("/feedback/<int:response_id>", methods=["POST"])
@login_required
def submit_feedback(response_id: int):
    ai_resp = AIResponse.query.get_or_404(response_id)
    session_obj = ai_resp.message.session
    if session_obj.user_id != current_user.id and not current_user.has_role("reviewer", "administrator"):
        abort(403)

    is_helpful = request.form.get("is_helpful", "true").lower() in {"true", "1", "yes", "on"}
    citation_ok = request.form.get("citation_accurate", "true").lower() in {"true", "1", "yes", "on"}
    rating = request.form.get("rating", type=int) or (5 if is_helpful else 2)
    comment = (request.form.get("comment") or "").strip()[:600]

    existing = AnswerFeedback.query.filter_by(
        ai_response_id=ai_resp.id, user_id=current_user.id
    ).first()
    if existing:
        existing.rating = max(1, min(5, rating))
        existing.is_helpful = is_helpful
        existing.citation_accurate = citation_ok
        existing.comment = comment or existing.comment
    else:
        db.session.add(
            AnswerFeedback(
                ai_response_id=ai_resp.id,
                user_id=current_user.id,
                rating=max(1, min(5, rating)),
                is_helpful=is_helpful,
                citation_accurate=citation_ok,
                comment=comment or None,
            )
        )
    db.session.commit()
    flash("Thank you! Your feedback has been recorded for legal quality evaluation.", "success")
    return redirect(url_for("chatbot.session_view", session_id=session_obj.id))


@chatbot_bp.route("/ask-ajax", methods=["POST"])
@login_required
def ask_ajax():
    """Optional AJAX endpoint for live inline query testing while keeping CSRF protection."""
    data = request.get_json(silent=True) or {}
    question = (data.get("question") or "").strip()
    if len(question) < 4:
        return jsonify({"error": "Question must be at least 4 characters."}), 400

    session_id = data.get("session_id")
    chat_session = None
    if session_id:
        chat_session = ChatSession.query.get(session_id)
        if chat_session and chat_session.user_id != current_user.id:
            return jsonify({"error": "Forbidden"}), 403

    pipeline = LegalRAGPipeline()
    res = pipeline.answer_question(
        question=question,
        language_preference=data.get("language", "auto"),
        user_id=current_user.id,
        chat_session=chat_session,
    )
    return jsonify(
        {
            "answer_text": res.answer_text,
            "detected_language": res.detected_language,
            "is_insufficient_evidence": res.is_insufficient_evidence,
            "validation_status": res.validation_status,
            "citations": [
                {
                    "act_title": c.cited_act_title,
                    "section_number": c.cited_section_number,
                    "source_url": c.source_url,
                    "is_verified": c.is_verified,
                }
                for c in res.citations
            ],
        }
    )
