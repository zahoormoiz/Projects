"""Research Blueprint: Folders, Saved Research, Bookmarks, Notes, History, and Report Export."""
from __future__ import annotations

from flask import (
    Blueprint,
    Response,
    abort,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user, login_required

from app.extensions import db
from app.forms.research_forms import (
    BookmarkForm,
    ResearchFolderForm,
    ResearchNoteForm,
    SavedResearchForm,
)
from app.models.chat import AIResponse, ChatSession
from app.models.legal_documents import LegalAct, LegalSection
from app.models.research import (
    Bookmark,
    ResearchFolder,
    ResearchNote,
    ResearchTag,
    SavedResearch,
)
from app.services.citation_service import format_citation_snapshot
from app.services.research_service import (
    attach_tags_to_saved_research,
    build_research_report_markdown,
)

research_bp = Blueprint("research", __name__, url_prefix="/research")


@research_bp.route("/saved", methods=["GET"])
@login_required
def saved_workspace():
    folder_id = request.args.get("folder_id", type=int)
    tag_slug = (request.args.get("tag") or "").strip()

    folders = (
        ResearchFolder.query.filter_by(user_id=current_user.id)
        .order_by(ResearchFolder.name.asc())
        .all()
    )
    active_folder = None
    items_q = SavedResearch.query.filter_by(user_id=current_user.id)
    if folder_id:
        active_folder = ResearchFolder.query.filter_by(
            id=folder_id, user_id=current_user.id
        ).first_or_404()
        items_q = items_q.filter_by(folder_id=active_folder.id)

    if tag_slug:
        items_q = items_q.join(SavedResearch.tags).filter(ResearchTag.slug == tag_slug)

    saved_items = items_q.order_by(SavedResearch.created_at.desc()).all()

    notes_q = ResearchNote.query.filter_by(user_id=current_user.id)
    if active_folder:
        notes_q = notes_q.filter_by(folder_id=active_folder.id)
    notes = notes_q.order_by(ResearchNote.updated_at.desc()).all()

    bookmarks = (
        Bookmark.query.filter_by(user_id=current_user.id)
        .order_by(Bookmark.created_at.desc())
        .all()
    )
    tags = (
        ResearchTag.query.filter_by(user_id=current_user.id)
        .order_by(ResearchTag.name.asc())
        .all()
    )

    folder_form = ResearchFolderForm()
    note_form = ResearchNoteForm()
    note_form.folder_id.choices = [(0, "No Folder")] + [(f.id, f.name) for f in folders]
    sections = (
        LegalSection.query.join(LegalAct)
        .filter(LegalAct.is_published.is_(True))
        .order_by(LegalAct.short_title.asc(), LegalSection.sort_order.asc())
        .limit(100)
        .all()
    )
    note_form.section_id.choices = [(0, "None")] + [
        (s.id, f"{s.act.short_title} Sec {s.section_number}: {s.title[:45]}") for s in sections
    ]

    saved_form = SavedResearchForm()
    saved_form.folder_id.choices = [(0, "General / Unassigned")] + [
        (f.id, f.name) for f in folders
    ]

    return render_template(
        "research/saved.html",
        folders=folders,
        active_folder=active_folder,
        saved_items=saved_items,
        notes=notes,
        bookmarks=bookmarks,
        tags=tags,
        active_tag=tag_slug,
        folder_form=folder_form,
        note_form=note_form,
        saved_form=saved_form,
    )


@research_bp.route("/history")
@login_required
def history():
    sessions = (
        ChatSession.query.filter_by(user_id=current_user.id)
        .order_by(ChatSession.updated_at.desc())
        .all()
    )
    return render_template("research/history.html", sessions=sessions)


@research_bp.route("/folders/<int:folder_id>")
@login_required
def folder_detail(folder_id: int):
    folder = ResearchFolder.query.get_or_404(folder_id)
    if folder.user_id != current_user.id:
        abort(403)
    return redirect(url_for("research.saved_workspace", folder_id=folder.id))


@research_bp.route("/folders/create", methods=["POST"])
@login_required
def create_folder():
    form = ResearchFolderForm()
    if form.validate_on_submit():
        name = form.name.data.strip()
        exists = ResearchFolder.query.filter_by(user_id=current_user.id, name=name).first()
        if exists:
            flash("You already have a folder with that name.", "warning")
            return redirect(url_for("research.saved_workspace"))
        folder = ResearchFolder(
            user_id=current_user.id,
            name=name,
            description=(form.description.data or "").strip() or None,
            color=form.color.data,
        )
        db.session.add(folder)
        db.session.commit()
        flash(f"Folder '{folder.name}' created.", "success")
    else:
        flash("Could not create folder. Please check your input.", "danger")
    return redirect(url_for("research.saved_workspace"))


@research_bp.route("/folders/<int:folder_id>/rename", methods=["POST"])
@login_required
def rename_folder(folder_id: int):
    folder = ResearchFolder.query.get_or_404(folder_id)
    if folder.user_id != current_user.id:
        abort(403)
    new_name = (request.form.get("name") or "").strip()
    if len(new_name) < 2 or len(new_name) > 120:
        flash("Folder name must be between 2 and 120 characters.", "danger")
        return redirect(url_for("research.saved_workspace", folder_id=folder.id))

    duplicate = ResearchFolder.query.filter(
        ResearchFolder.user_id == current_user.id,
        ResearchFolder.name == new_name,
        ResearchFolder.id != folder.id,
    ).first()
    if duplicate:
        flash("Another folder already uses this name.", "warning")
        return redirect(url_for("research.saved_workspace", folder_id=folder.id))

    folder.name = new_name
    db.session.commit()
    flash(f"Folder renamed to '{folder.name}'.", "success")
    return redirect(url_for("research.saved_workspace", folder_id=folder.id))


@research_bp.route("/folders/<int:folder_id>/delete", methods=["POST"])
@login_required
def delete_folder(folder_id: int):
    folder = ResearchFolder.query.get_or_404(folder_id)
    if folder.user_id != current_user.id:
        abort(403)
    db.session.delete(folder)
    db.session.commit()
    flash("Folder and its saved research items removed.", "info")
    return redirect(url_for("research.saved_workspace"))


@research_bp.route("/saved/create", methods=["POST"])
@login_required
def create_saved_research():
    form = SavedResearchForm()
    folders = ResearchFolder.query.filter_by(user_id=current_user.id).all()
    form.folder_id.choices = [(0, "General")] + [(f.id, f.name) for f in folders]
    if form.validate_on_submit():
        fid = form.folder_id.data if form.folder_id.data and form.folder_id.data > 0 else None
        item = SavedResearch(
            user_id=current_user.id,
            folder_id=fid,
            title=form.title.data.strip(),
            question_text=(form.question_text.data or "").strip() or None,
            summary_text=form.summary_text.data.strip(),
            citation_snapshot=(form.citation_snapshot.data or "").strip() or None,
            source_url=(form.source_url.data or "").strip() or None,
        )
        db.session.add(item)
        db.session.flush()
        attach_tags_to_saved_research(current_user.id, item, form.tags.data or "")
        db.session.commit()
        flash("Research item saved to your workspace.", "success")
    else:
        flash("Invalid saved research fields.", "danger")
    return redirect(url_for("research.saved_workspace"))


@research_bp.route("/save-answer/<int:response_id>", methods=["POST"])
@login_required
def save_ai_answer(response_id: int):
    ai_resp = AIResponse.query.get_or_404(response_id)
    if ai_resp.message.session.user_id != current_user.id:
        abort(403)

    folder_id = request.form.get("folder_id", type=int) or None
    if folder_id:
        folder = ResearchFolder.query.filter_by(id=folder_id, user_id=current_user.id).first()
        if folder is None:
            abort(403)

    # Locate preceding user question in session
    question_text = ai_resp.message.session.title
    msgs = ai_resp.message.session.messages
    for idx, m in enumerate(msgs):
        if m.id == ai_resp.message_id and idx > 0:
            question_text = msgs[idx - 1].content
            break

    cit_snapshot = format_citation_snapshot(ai_resp.citations)
    first_cit = ai_resp.citations[0] if ai_resp.citations else None

    item = SavedResearch(
        user_id=current_user.id,
        folder_id=folder_id,
        ai_response_id=ai_resp.id,
        section_id=first_cit.section_id if first_cit else None,
        title=(question_text or "AI Legal Research")[:190],
        question_text=question_text,
        summary_text=ai_resp.answer_text,
        citation_snapshot=cit_snapshot or None,
        source_url=first_cit.source_url if first_cit else None,
    )
    db.session.add(item)
    db.session.flush()
    tags_str = request.form.get("tags", "")
    if tags_str:
        attach_tags_to_saved_research(current_user.id, item, tags_str)
    db.session.commit()
    flash("AI answer and verified citations saved to your Research Workspace.", "success")
    return redirect(url_for("chatbot.session_view", session_id=ai_resp.message.session_id))


@research_bp.route("/save-section/<int:section_id>", methods=["POST"])
@login_required
def save_legal_section(section_id: int):
    sec = LegalSection.query.get_or_404(section_id)
    folder = ResearchFolder.query.filter_by(user_id=current_user.id).first()
    item = SavedResearch(
        user_id=current_user.id,
        folder_id=folder.id if folder else None,
        section_id=sec.id,
        title=f"{sec.act.short_title} Section {sec.section_number}: {sec.title}"[:195],
        question_text=f"Statutory Reference: {sec.act.title}",
        summary_text=sec.plain_english_summary or sec.full_text[:1200],
        citation_snapshot=f"{sec.act.title} (Section {sec.section_number})",
        source_url=sec.act.source_url,
    )
    db.session.add(item)
    db.session.commit()
    flash(f"Saved Section {sec.section_number} of {sec.act.short_title} to your workspace.", "success")
    return redirect(url_for("legal.section_detail", section_id=sec.id))


@research_bp.route("/saved/<int:item_id>/delete", methods=["POST"])
@login_required
def delete_saved_research(item_id: int):
    item = SavedResearch.query.get_or_404(item_id)
    if item.user_id != current_user.id:
        abort(403)
    db.session.delete(item)
    db.session.commit()
    flash("Saved research item deleted.", "info")
    return redirect(url_for("research.saved_workspace"))


@research_bp.route("/notes/create", methods=["POST"])
@login_required
def create_note():
    form = ResearchNoteForm()
    folders = ResearchFolder.query.filter_by(user_id=current_user.id).all()
    form.folder_id.choices = [(0, "No Folder")] + [(f.id, f.name) for f in folders]
    sections = LegalSection.query.limit(200).all()
    form.section_id.choices = [(0, "None")] + [(s.id, s.section_number) for s in sections]

    if form.validate_on_submit():
        fid = form.folder_id.data if form.folder_id.data and form.folder_id.data > 0 else None
        sid = form.section_id.data if form.section_id.data and form.section_id.data > 0 else None
        note = ResearchNote(
            user_id=current_user.id,
            folder_id=fid,
            section_id=sid,
            title=form.title.data.strip(),
            content=form.content.data.strip(),
        )
        db.session.add(note)
        db.session.commit()
        flash("Research note created.", "success")
    else:
        flash("Could not save note; title and content are required.", "danger")
    return redirect(url_for("research.saved_workspace"))


@research_bp.route("/notes/<int:note_id>/edit", methods=["POST"])
@login_required
def edit_note(note_id: int):
    note = ResearchNote.query.get_or_404(note_id)
    if note.user_id != current_user.id:
        abort(403)
    title = (request.form.get("title") or "").strip()
    content = (request.form.get("content") or "").strip()
    if len(title) < 2 or len(content) < 5:
        flash("Note title and content cannot be empty.", "danger")
        return redirect(url_for("research.saved_workspace"))
    note.title = title[:180]
    note.content = content
    db.session.commit()
    flash("Research note updated.", "success")
    return redirect(url_for("research.saved_workspace"))


@research_bp.route("/notes/<int:note_id>/delete", methods=["POST"])
@login_required
def delete_note(note_id: int):
    note = ResearchNote.query.get_or_404(note_id)
    if note.user_id != current_user.id:
        abort(403)
    db.session.delete(note)
    db.session.commit()
    flash("Research note deleted.", "info")
    return redirect(url_for("research.saved_workspace"))


@research_bp.route("/bookmarks/toggle", methods=["POST"])
@login_required
def toggle_bookmark():
    act_id = request.form.get("act_id", type=int) or None
    section_id = request.form.get("section_id", type=int) or None
    label = (request.form.get("label") or "").strip()

    if section_id:
        sec = LegalSection.query.get_or_404(section_id)
        existing = Bookmark.query.filter_by(user_id=current_user.id, section_id=sec.id).first()
        if existing:
            db.session.delete(existing)
            db.session.commit()
            flash("Bookmark removed.", "info")
        else:
            db.session.add(
                Bookmark(
                    user_id=current_user.id,
                    act_id=sec.act_id,
                    section_id=sec.id,
                    label=label or f"{sec.act.short_title} Sec {sec.section_number}: {sec.title}"[:155],
                )
            )
            db.session.commit()
            flash("Section bookmarked.", "success")
        return redirect(request.referrer or url_for("legal.section_detail", section_id=sec.id))

    if act_id:
        act = LegalAct.query.get_or_404(act_id)
        existing = Bookmark.query.filter_by(
            user_id=current_user.id, act_id=act.id, section_id=None
        ).first()
        if existing:
            db.session.delete(existing)
            db.session.commit()
            flash("Act bookmark removed.", "info")
        else:
            db.session.add(
                Bookmark(
                    user_id=current_user.id,
                    act_id=act.id,
                    label=label or f"{act.short_title} ({act.year})",
                )
            )
            db.session.commit()
            flash("Act bookmarked.", "success")
        return redirect(request.referrer or url_for("legal.act_detail", act_id=act.id))

    flash("Nothing selected to bookmark.", "warning")
    return redirect(url_for("research.saved_workspace"))


@research_bp.route("/bookmarks/<int:bookmark_id>/delete", methods=["POST"])
@login_required
def delete_bookmark(bookmark_id: int):
    bm = Bookmark.query.get_or_404(bookmark_id)
    if bm.user_id != current_user.id:
        abort(403)
    db.session.delete(bm)
    db.session.commit()
    flash("Bookmark deleted.", "info")
    return redirect(url_for("research.saved_workspace"))


@research_bp.route("/export")
@login_required
def export_report():
    folder_id = request.args.get("folder_id", type=int)
    folder = None
    items_q = SavedResearch.query.filter_by(user_id=current_user.id)
    notes_q = ResearchNote.query.filter_by(user_id=current_user.id)
    if folder_id:
        folder = ResearchFolder.query.filter_by(
            id=folder_id, user_id=current_user.id
        ).first_or_404()
        items_q = items_q.filter_by(folder_id=folder.id)
        notes_q = notes_q.filter_by(folder_id=folder.id)

    md = build_research_report_markdown(
        user_name=current_user.full_name,
        folder=folder,
        items=items_q.order_by(SavedResearch.created_at.desc()).all(),
        notes=notes_q.order_by(ResearchNote.created_at.desc()).all(),
    )
    filename = "legallens_pk_research_report.md"
    return Response(
        md,
        mimetype="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )
