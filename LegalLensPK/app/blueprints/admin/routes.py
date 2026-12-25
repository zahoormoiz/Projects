"""Admin Blueprint: Corpus CRUD, PDF Ingestion, Index Rebuild, Users/Roles, Settings, Audit Logs."""
from __future__ import annotations

import csv
import io
import os
import tempfile
from datetime import date

from flask import Blueprint, Response, abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy import func

from app.ai.ingestion.pipeline import ingest_pdf_into_act, rebuild_all_search_indexes
from app.extensions import db
from app.forms.admin_forms import SystemSettingForm
from app.forms.legal_forms import (
    LegalActForm,
    LegalCategoryForm,
    LegalChapterForm,
    LegalCollectionForm,
    LegalKeywordForm,
    LegalSectionForm,
)
from app.models.administration import (
    AuditLog,
    EvaluationQuestion,
    IngestionLog,
    SystemSetting,
)
from app.models.ai_retrieval import LegalChunk, RetrievalLog, SearchIndex
from app.models.authentication import LoginActivity, Role, User, UserRole
from app.models.chat import AIResponse, AnswerFeedback, ChatSession
from app.models.legal_documents import (
    DocumentVersion,
    LegalAct,
    LegalChapter,
    LegalSection,
)
from app.models.legal_taxonomy import (
    ActCategory,
    Jurisdiction,
    LegalCategory,
    LegalCollection,
    LegalKeyword,
)
from app.models.uploads import ProcessingJob, UploadedDocument
from app.services.audit_service import record_audit_log
from app.services.auth_service import roles_required
from app.services.document_service import is_allowed_pdf
from app.services.legal_service import get_act_hierarchy
from app.services.research_service import slugify_tag

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/")
@roles_required("administrator")
def dashboard():
    avg_latency = db.session.query(func.avg(RetrievalLog.latency_ms)).scalar()
    stats = {
        "users": User.query.count(),
        "active_users": User.query.filter_by(is_active=True).count(),
        "acts": LegalAct.query.count(),
        "published_acts": LegalAct.query.filter_by(is_published=True).count(),
        "sections": LegalSection.query.count(),
        "chunks": LegalChunk.query.count(),
        "documents": UploadedDocument.query.count(),
        "failed_doc_jobs": ProcessingJob.query.filter_by(status="failed").count(),
        "chats": ChatSession.query.count(),
        "ai_responses": AIResponse.query.count(),
        "verified_responses": AIResponse.query.filter_by(validation_status="verified").count(),
        "insufficient_responses": AIResponse.query.filter_by(is_insufficient_evidence=True).count(),
        "eval_questions": EvaluationQuestion.query.count(),
        "approved_evals": EvaluationQuestion.query.filter_by(reviewer_status="approved").count(),
        "failed_ingestions": IngestionLog.query.filter_by(status="failed").count(),
        "pending_feedback": AnswerFeedback.query.filter_by(review_status="pending").count(),
        "failed_logins": LoginActivity.query.filter_by(status="failed").count(),
        "retrieval_queries": RetrievalLog.query.count(),
        "avg_retrieval_ms": round(float(avg_latency or 0.0), 1),
    }

    # Analytics for interactive Chart.js visualizations
    acts = LegalAct.query.order_by(LegalAct.short_title.asc()).all()
    jur_counts: dict[str, int] = {}
    for act in acts:
        j_label = f"{act.jurisdiction.name} ({act.jurisdiction.level.title()})"
        jur_counts[j_label] = jur_counts.get(j_label, 0) + 1

    chart_data = {
        "acts_labels": [a.short_title for a in acts],
        "sections_counts": [len(a.sections) for a in acts],
        "jurisdiction_labels": list(jur_counts.keys()),
        "jurisdiction_counts": list(jur_counts.values()),
        "lang_counts": {
            "English": RetrievalLog.query.filter_by(detected_language="en").count(),
            "Urdu": RetrievalLog.query.filter_by(detected_language="ur").count(),
            "Roman Urdu": RetrievalLog.query.filter_by(detected_language="roman_ur").count(),
        },
        "response_status": {
            "Verified": AIResponse.query.filter_by(validation_status="verified").count(),
            "Insufficient Evidence": AIResponse.query.filter_by(validation_status="rejected_insufficient").count(),
            "API Fallback": AIResponse.query.filter_by(validation_status="api_unavailable").count(),
        },
    }

    db_uri = str(current_app.config.get("SQLALCHEMY_DATABASE_URI", ""))
    system_info = {
        "db_engine": "PostgreSQL" if "postgresql" in db_uri else "SQLite",
        "gemini_model": current_app.config.get("GEMINI_MODEL", "N/A"),
        "transformers_mode": (
            "HuggingFace Local" if current_app.config.get("ENABLE_LOCAL_TRANSFORMERS") else "Deterministic Hash Fallback"
        ),
        "embedding_model": current_app.config.get("EMBEDDING_MODEL_NAME", ""),
    }

    indexes = SearchIndex.query.all()
    recent_ingestions = IngestionLog.query.order_by(IngestionLog.created_at.desc()).limit(6).all()
    recent_feedback = AnswerFeedback.query.order_by(AnswerFeedback.created_at.desc()).limit(6).all()
    recent_logins = LoginActivity.query.order_by(LoginActivity.created_at.desc()).limit(6).all()
    recent_audits = AuditLog.query.order_by(AuditLog.created_at.desc()).limit(6).all()

    return render_template(
        "admin/dashboard.html",
        stats=stats,
        chart_data=chart_data,
        system_info=system_info,
        indexes=indexes,
        recent_ingestions=recent_ingestions,
        recent_feedback=recent_feedback,
        recent_logins=recent_logins,
        recent_audits=recent_audits,
    )


@admin_bp.route("/feedback/<int:feedback_id>/review", methods=["POST"])
@roles_required("administrator")
def review_feedback(feedback_id: int):
    fb = AnswerFeedback.query.get_or_404(feedback_id)
    new_status = request.form.get("review_status", "resolved")
    if new_status in {"pending", "reviewed", "resolved"}:
        fb.review_status = new_status
        record_audit_log(
            "feedback_moderated",
            "AnswerFeedback",
            fb.id,
            user_id=current_user.id,
            details={"review_status": new_status},
        )
        db.session.commit()
        flash(f"Feedback #{fb.id} marked as {new_status}.", "success")
    return redirect(request.referrer or url_for("admin.dashboard"))


@admin_bp.route("/legal-data")
@roles_required("administrator")
def legal_data():
    acts = LegalAct.query.order_by(LegalAct.year.desc(), LegalAct.title.asc()).all()
    categories = LegalCategory.query.order_by(LegalCategory.sort_order.asc()).all()
    keywords = LegalKeyword.query.order_by(LegalKeyword.term.asc()).all()
    collections = LegalCollection.query.order_by(LegalCollection.name.asc()).all()
    jurisdictions = Jurisdiction.query.order_by(Jurisdiction.name.asc()).all()

    act_form = LegalActForm()
    act_form.jurisdiction_id.choices = [(j.id, f"{j.name} ({j.level})") for j in jurisdictions]
    act_form.category_id.choices = [(0, "None")] + [(c.id, c.name) for c in categories]

    cat_form = LegalCategoryForm()
    kw_form = LegalKeywordForm()
    kw_form.category_id.choices = [(0, "None")] + [(c.id, c.name) for c in categories]
    col_form = LegalCollectionForm()

    return render_template(
        "admin/legal_data.html",
        acts=acts,
        categories=categories,
        keywords=keywords,
        collections=collections,
        act_form=act_form,
        cat_form=cat_form,
        kw_form=kw_form,
        col_form=col_form,
    )


@admin_bp.route("/acts/create", methods=["POST"])
@roles_required("administrator")
def create_act():
    form = LegalActForm()
    jurisdictions = Jurisdiction.query.all()
    categories = LegalCategory.query.all()
    form.jurisdiction_id.choices = [(j.id, j.name) for j in jurisdictions]
    form.category_id.choices = [(0, "None")] + [(c.id, c.name) for c in categories]

    if form.validate_on_submit():
        try:
            act = LegalAct(
                title=form.title.data.strip(),
                short_title=form.short_title.data.strip(),
                act_number=(form.act_number.data or "").strip() or None,
                year=form.year.data,
                jurisdiction_id=form.jurisdiction_id.data,
                language=form.language.data,
                source_url=form.source_url.data.strip(),
                source_type=form.source_type.data,
                version_identifier=form.version_identifier.data.strip(),
                verification_date=date.today(),
                amendment_status=form.amendment_status.data.strip(),
                processing_status="verified",
                summary=(form.summary.data or "").strip() or None,
                is_published=form.is_published.data,
                is_featured=form.is_featured.data,
                created_by=current_user.id,
            )
            db.session.add(act)
            db.session.flush()

            ver = DocumentVersion(
                act_id=act.id,
                version_label=f"Verified ({act.version_identifier})",
                version_identifier=act.version_identifier,
                verification_date=date.today(),
                source_url=act.source_url,
                is_current=True,
            )
            db.session.add(ver)
            db.session.flush()

            db.session.add(
                LegalChapter(
                    version_id=ver.id,
                    chapter_number="I",
                    title="Preliminary & Core Provisions",
                    sort_order=1,
                )
            )

            if form.category_id.data and form.category_id.data > 0:
                db.session.add(
                    ActCategory(act_id=act.id, category_id=form.category_id.data, is_primary=True)
                )

            record_audit_log("act_created", "LegalAct", act.id, user_id=current_user.id)
            db.session.commit()
            flash(f"Legal Act '{act.short_title}' created.", "success")
            return redirect(url_for("admin.manage_act", act_id=act.id))
        except Exception as exc:
            db.session.rollback()
            flash(f"Error creating Act: {exc}", "danger")
    else:
        for errs in form.errors.values():
            for e in errs:
                flash(e, "danger")
    return redirect(url_for("admin.legal_data"))


@admin_bp.route("/acts/<int:act_id>", methods=["GET", "POST"])
@roles_required("administrator")
def manage_act(act_id: int):
    act = LegalAct.query.get_or_404(act_id)
    jurisdictions = Jurisdiction.query.all()
    categories = LegalCategory.query.all()
    form = LegalActForm(obj=act)
    form.jurisdiction_id.choices = [(j.id, j.name) for j in jurisdictions]
    form.category_id.choices = [(0, "None")] + [(c.id, c.name) for c in categories]

    if request.method == "POST" and "save_act" in request.form and form.validate_on_submit():
        try:
            act.title = form.title.data.strip()
            act.short_title = form.short_title.data.strip()
            act.act_number = (form.act_number.data or "").strip() or None
            act.year = form.year.data
            act.jurisdiction_id = form.jurisdiction_id.data
            act.language = form.language.data
            act.source_url = form.source_url.data.strip()
            act.source_type = form.source_type.data
            act.version_identifier = form.version_identifier.data.strip()
            act.amendment_status = form.amendment_status.data.strip()
            act.summary = (form.summary.data or "").strip() or None
            act.is_published = form.is_published.data
            act.is_featured = form.is_featured.data
            record_audit_log("act_updated", "LegalAct", act.id, user_id=current_user.id)
            db.session.commit()
            flash("Legal Act metadata updated.", "success")
            return redirect(url_for("admin.manage_act", act_id=act.id))
        except Exception as exc:
            db.session.rollback()
            flash(f"Update failed: {exc}", "danger")

    hierarchy = get_act_hierarchy(act)
    chapters = [h["chapter"] for h in hierarchy]
    chapter_form = LegalChapterForm()
    section_form = LegalSectionForm()
    section_form.chapter_id.choices = [(c.id, f"{c.chapter_number}: {c.title}") for c in chapters]

    return render_template(
        "admin/manage_act.html",
        act=act,
        form=form,
        hierarchy=hierarchy,
        chapter_form=chapter_form,
        section_form=section_form,
    )


@admin_bp.route("/acts/<int:act_id>/delete", methods=["POST"])
@roles_required("administrator")
def delete_act(act_id: int):
    act = LegalAct.query.get_or_404(act_id)
    title = act.short_title
    record_audit_log("act_deleted", "LegalAct", act.id, user_id=current_user.id, details={"title": title})
    db.session.delete(act)
    db.session.commit()
    flash(f"Deleted Act '{title}'. Rebuild search indexes to sync retrieval.", "info")
    return redirect(url_for("admin.legal_data"))


@admin_bp.route("/acts/<int:act_id>/chapters/create", methods=["POST"])
@roles_required("administrator")
def create_chapter(act_id: int):
    act = LegalAct.query.get_or_404(act_id)
    version = act.current_version
    if version is None:
        abort(400)
    form = LegalChapterForm()
    if form.validate_on_submit():
        chap = LegalChapter(
            version_id=version.id,
            chapter_number=form.chapter_number.data.strip(),
            title=form.title.data.strip(),
            sort_order=form.sort_order.data,
            summary=(form.summary.data or "").strip() or None,
        )
        db.session.add(chap)
        db.session.commit()
        flash(f"Chapter '{chap.chapter_number}' added.", "success")
    else:
        flash("Invalid chapter fields.", "danger")
    return redirect(url_for("admin.manage_act", act_id=act.id))


@admin_bp.route("/acts/<int:act_id>/sections/create", methods=["POST"])
@roles_required("administrator")
def create_section(act_id: int):
    act = LegalAct.query.get_or_404(act_id)
    hierarchy = get_act_hierarchy(act)
    chapters = [h["chapter"] for h in hierarchy]
    form = LegalSectionForm()
    form.chapter_id.choices = [(c.id, c.chapter_number) for c in chapters]

    if form.validate_on_submit():
        try:
            sec = LegalSection(
                chapter_id=form.chapter_id.data,
                act_id=act.id,
                section_number=form.section_number.data.strip(),
                title=form.title.data.strip(),
                full_text=form.full_text.data.strip(),
                plain_english_summary=(form.plain_english_summary.data or "").strip() or None,
                urdu_summary=(form.urdu_summary.data or "").strip() or None,
                penalty_summary=(form.penalty_summary.data or "").strip() or None,
                sort_order=form.sort_order.data,
            )
            db.session.add(sec)
            db.session.flush()
            db.session.add(
                LegalChunk(
                    section_id=sec.id,
                    act_id=act.id,
                    chunk_index=0,
                    chunk_text=sec.full_text,
                    token_count=len(sec.full_text.split()),
                    char_count=len(sec.full_text),
                    heading_context=f"{act.title} > Section {sec.section_number}: {sec.title}"[:295],
                    language=act.language,
                )
            )
            record_audit_log("section_created", "LegalSection", sec.id, user_id=current_user.id)
            db.session.commit()
            flash(f"Section {sec.section_number} added and chunked.", "success")
        except Exception as exc:
            db.session.rollback()
            flash(f"Failed to add section: {exc}", "danger")
    else:
        for errs in form.errors.values():
            for e in errs:
                flash(e, "danger")
    return redirect(url_for("admin.manage_act", act_id=act.id))


@admin_bp.route("/sections/<int:section_id>/edit", methods=["POST"])
@roles_required("administrator")
def edit_section(section_id: int):
    sec = LegalSection.query.get_or_404(section_id)
    title = (request.form.get("title") or "").strip()
    full_text = (request.form.get("full_text") or "").strip()
    plain = (request.form.get("plain_english_summary") or "").strip()
    if len(title) < 2 or len(full_text) < 10:
        flash("Section title and statutory text are required.", "danger")
        return redirect(url_for("admin.manage_act", act_id=sec.act_id))
    sec.title = title[:255]
    sec.full_text = full_text
    sec.plain_english_summary = plain or None
    for ch in sec.chunks:
        if ch.chunk_index == 0:
            ch.chunk_text = full_text
            ch.token_count = len(full_text.split())
            ch.char_count = len(full_text)
    record_audit_log("section_updated", "LegalSection", sec.id, user_id=current_user.id)
    db.session.commit()
    flash(f"Section {sec.section_number} updated.", "success")
    return redirect(url_for("admin.manage_act", act_id=sec.act_id))


@admin_bp.route("/sections/<int:section_id>/delete", methods=["POST"])
@roles_required("administrator")
def delete_section(section_id: int):
    sec = LegalSection.query.get_or_404(section_id)
    act_id = sec.act_id
    record_audit_log("section_deleted", "LegalSection", sec.id, user_id=current_user.id)
    db.session.delete(sec)
    db.session.commit()
    flash("Section deleted.", "info")
    return redirect(url_for("admin.manage_act", act_id=act_id))


@admin_bp.route("/acts/<int:act_id>/ingest-pdf", methods=["POST"])
@roles_required("administrator")
def ingest_pdf(act_id: int):
    act = LegalAct.query.get_or_404(act_id)
    file_obj = request.files.get("pdf_file")
    if not file_obj:
        flash("Please choose a verified statutory PDF.", "danger")
        return redirect(url_for("admin.manage_act", act_id=act.id))
    ok, err = is_allowed_pdf(file_obj.filename, file_obj.stream)
    if not ok:
        flash(err, "danger")
        return redirect(url_for("admin.manage_act", act_id=act.id))

    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
        file_obj.save(tmp.name)
        tmp_path = tmp.name
    try:
        log = ingest_pdf_into_act(act, tmp_path, initiated_by_id=current_user.id, rebuild_index=True)
        if log.status == "completed":
            flash(
                f"Ingested {log.sections_extracted} sections and {log.chunks_created} chunks from PDF.",
                "success",
            )
        else:
            flash(f"Ingestion failed: {log.error_message}", "danger")
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
    return redirect(url_for("admin.manage_act", act_id=act.id))


@admin_bp.route("/categories/create", methods=["POST"])
@roles_required("administrator")
def create_category():
    form = LegalCategoryForm()
    if form.validate_on_submit():
        name = form.name.data.strip()
        slug = slugify_tag(name)
        if LegalCategory.query.filter((LegalCategory.name == name) | (LegalCategory.slug == slug)).first():
            flash("Category already exists.", "warning")
        else:
            db.session.add(
                LegalCategory(
                    name=name,
                    slug=slug,
                    description=(form.description.data or "").strip() or None,
                    icon=(form.icon.data or "bi-book").strip(),
                )
            )
            db.session.commit()
            flash(f"Category '{name}' created.", "success")
    return redirect(url_for("admin.legal_data"))


@admin_bp.route("/keywords/create", methods=["POST"])
@roles_required("administrator")
def create_keyword():
    form = LegalKeywordForm()
    cats = LegalCategory.query.all()
    form.category_id.choices = [(0, "None")] + [(c.id, c.name) for c in cats]
    if form.validate_on_submit():
        term = form.term.data.strip()
        if LegalKeyword.query.filter_by(term=term).first():
            flash("Keyword already exists.", "warning")
        else:
            db.session.add(
                LegalKeyword(
                    term=term,
                    language=form.language.data,
                    normalized_term=form.normalized_term.data.strip(),
                    category_id=form.category_id.data if form.category_id.data else None,
                )
            )
            db.session.commit()
            flash(f"Keyword '{term}' added.", "success")
    return redirect(url_for("admin.legal_data"))


@admin_bp.route("/collections/create", methods=["POST"])
@roles_required("administrator")
def create_collection():
    form = LegalCollectionForm()
    if form.validate_on_submit():
        name = form.name.data.strip()
        slug = slugify_tag(name)
        if LegalCollection.query.filter((LegalCollection.name == name) | (LegalCollection.slug == slug)).first():
            flash("Collection already exists.", "warning")
        else:
            db.session.add(
                LegalCollection(
                    name=name,
                    slug=slug,
                    description=(form.description.data or "").strip() or None,
                    curator_id=current_user.id,
                    is_public=form.is_public.data,
                )
            )
            db.session.commit()
            flash(f"Collection '{name}' created.", "success")
    return redirect(url_for("admin.legal_data"))


@admin_bp.route("/rebuild-indexes", methods=["POST"])
@roles_required("administrator")
def rebuild_indexes():
    counts = rebuild_all_search_indexes()
    record_audit_log("indexes_rebuilt", "SearchIndex", "all", user_id=current_user.id, details=counts, commit=True)
    flash(
        f"Rebuilt BM25 ({counts['bm25_chunks']} chunks) and FAISS dense ({counts['dense_chunks']} chunks) indexes.",
        "success",
    )
    return redirect(request.referrer or url_for("admin.dashboard"))


@admin_bp.route("/users")
@roles_required("administrator")
def users():
    q = (request.args.get("q") or "").strip()
    role_filter = (request.args.get("role") or "").strip()
    page = request.args.get("page", 1, type=int)

    user_q = User.query
    if q:
        like = f"%{q}%"
        user_q = user_q.filter((User.full_name.ilike(like)) | (User.email.ilike(like)))
    if role_filter:
        user_q = user_q.join(UserRole, User.id == UserRole.user_id).join(Role, UserRole.role_id == Role.id).filter(Role.name == role_filter)

    pagination = user_q.order_by(User.created_at.desc()).paginate(page=page, per_page=15, error_out=False)
    all_roles = Role.query.order_by(Role.id.asc()).all()
    return render_template(
        "admin/users.html",
        users=pagination.items,
        pagination=pagination,
        roles=all_roles,
        query=q,
        role_filter=role_filter,
    )


@admin_bp.route("/users/<int:user_id>/role", methods=["POST"])
@roles_required("administrator")
def update_user_role(user_id: int):
    target = User.query.get_or_404(user_id)
    role_id = request.form.get("role_id", type=int)
    role = Role.query.get_or_404(role_id)

    UserRole.query.filter_by(user_id=target.id).delete()
    db.session.add(
        UserRole(user_id=target.id, role_id=role.id, assigned_by=current_user.id, is_primary=True)
    )
    record_audit_log(
        "user_role_updated",
        "User",
        target.id,
        user_id=current_user.id,
        details={"new_role": role.name},
    )
    db.session.commit()
    flash(f"Updated {target.full_name}'s role to {role.display_name}.", "success")
    return redirect(url_for("admin.users"))


@admin_bp.route("/users/<int:user_id>/toggle-active", methods=["POST"])
@roles_required("administrator")
def toggle_user_active(user_id: int):
    target = User.query.get_or_404(user_id)
    if target.id == current_user.id:
        flash("You cannot deactivate your own administrator account.", "warning")
        return redirect(url_for("admin.users"))
    target.is_active = not target.is_active
    record_audit_log(
        "user_status_toggled",
        "User",
        target.id,
        user_id=current_user.id,
        details={"is_active": target.is_active},
    )
    db.session.commit()
    flash(f"Account '{target.email}' is now {'active' if target.is_active else 'disabled'}.", "info")
    return redirect(url_for("admin.users"))


@admin_bp.route("/settings", methods=["GET", "POST"])
@roles_required("administrator")
def settings():
    form = SystemSettingForm()
    if form.validate_on_submit():
        key = form.key.data.strip()
        setting = SystemSetting.query.filter_by(key=key).first()
        if setting is None:
            setting = SystemSetting(key=key)
            db.session.add(setting)
        setting.value = form.value.data.strip()
        setting.value_type = form.value_type.data
        setting.category = form.category.data
        setting.description = (form.description.data or "").strip() or None
        setting.is_public = form.is_public.data
        setting.updated_by = current_user.id
        record_audit_log("system_setting_saved", "SystemSetting", key, user_id=current_user.id)
        db.session.commit()
        flash(f"System setting '{key}' saved.", "success")
        return redirect(url_for("admin.settings"))

    action_filter = (request.args.get("action") or "").strip()
    page = request.args.get("page", 1, type=int)

    all_settings = SystemSetting.query.order_by(SystemSetting.category.asc(), SystemSetting.key.asc()).all()
    audit_q = AuditLog.query
    if action_filter:
        audit_q = audit_q.filter(AuditLog.action.ilike(f"%{action_filter}%"))
    audit_pagination = audit_q.order_by(AuditLog.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    return render_template(
        "admin/settings.html",
        form=form,
        settings=all_settings,
        audit_logs=audit_pagination.items,
        audit_pagination=audit_pagination,
        action_filter=action_filter,
    )


@admin_bp.route("/audit-logs/export")
@roles_required("administrator")
def export_audit_logs():
    logs = AuditLog.query.order_by(AuditLog.created_at.desc()).limit(1000).all()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID", "Timestamp (UTC)", "User Email", "Action", "Entity Type", "Entity ID", "IP Address", "Details"])
    for log in logs:
        writer.writerow([
            log.id,
            log.created_at.strftime("%Y-%m-%d %H:%M:%S"),
            log.user.email if log.user else "system",
            log.action,
            log.entity_type,
            log.entity_id or "",
            log.ip_address or "",
            log.details_json or "{}",
        ])
    return Response(
        output.getvalue(),
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=legallens_pk_audit_logs.csv"},
    )


@admin_bp.route("/settings/<int:setting_id>/delete", methods=["POST"])
@roles_required("administrator")
def delete_setting(setting_id: int):
    setting = SystemSetting.query.get_or_404(setting_id)
    key = setting.key
    db.session.delete(setting)
    record_audit_log("system_setting_deleted", "SystemSetting", key, user_id=current_user.id)
    db.session.commit()
    flash(f"Deleted system setting '{key}'.", "info")
    return redirect(url_for("admin.settings"))
