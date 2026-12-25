"""Documents Blueprint: Private PDF Upload, Text Extraction, Summarization, and Q&A."""
from __future__ import annotations

from flask import Blueprint, abort, flash, redirect, render_template, url_for
from flask_login import current_user, login_required

from app.forms.upload_forms import DocumentQuestionForm, DocumentUploadForm
from app.models.uploads import UploadedDocument
from app.services.document_service import (
    answer_document_question,
    delete_uploaded_document,
    is_allowed_pdf,
    log_document_access,
    save_and_process_uploaded_pdf,
)

documents_bp = Blueprint("documents", __name__, url_prefix="/documents")


@documents_bp.route("/", methods=["GET", "POST"])
@login_required
def index():
    form = DocumentUploadForm()
    if form.validate_on_submit():
        file_obj = form.pdf_file.data
        ok, err_msg = is_allowed_pdf(file_obj.filename, file_obj.stream)
        if not ok:
            flash(err_msg, "danger")
            return redirect(url_for("documents.index"))

        doc = save_and_process_uploaded_pdf(
            user_id=current_user.id,
            file_storage=file_obj,
            title=form.title.data,
            description=form.description.data or "",
        )
        flash(
            f"Document '{doc.title}' uploaded ({doc.page_count} page(s)) and processed.",
            "success",
        )
        return redirect(url_for("documents.detail", document_id=doc.id))

    docs = (
        UploadedDocument.query.filter_by(user_id=current_user.id)
        .order_by(UploadedDocument.created_at.desc())
        .all()
    )
    return render_template("documents/upload.html", form=form, documents=docs)


@documents_bp.route("/<int:document_id>", methods=["GET", "POST"])
@login_required
def detail(document_id: int):
    doc = UploadedDocument.query.get_or_404(document_id)
    if doc.user_id != current_user.id:
        abort(403)

    qa_form = DocumentQuestionForm()
    qa_result = None
    last_question = None

    if qa_form.validate_on_submit():
        last_question = qa_form.question.data.strip()
        qa_result = answer_document_question(doc, last_question)
        log_document_access(doc.id, current_user.id, "qa_query")
    else:
        log_document_access(doc.id, current_user.id, "view")

    return render_template(
        "documents/detail.html",
        doc=doc,
        qa_form=qa_form,
        qa_result=qa_result,
        last_question=last_question,
    )


@documents_bp.route("/<int:document_id>/delete", methods=["POST"])
@login_required
def delete(document_id: int):
    doc = UploadedDocument.query.get_or_404(document_id)
    if doc.user_id != current_user.id:
        abort(403)
    title = doc.title
    delete_uploaded_document(doc)
    flash(f"Document '{title}' permanently deleted.", "info")
    return redirect(url_for("documents.index"))
