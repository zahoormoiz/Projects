"""Dashboard Blueprint: Landing page, About page, and Authenticated User Dashboard."""
from __future__ import annotations

from flask import Blueprint, render_template
from flask_login import current_user, login_required

from app.models.chat import ChatSession
from app.models.legal_documents import LegalAct, LegalSection
from app.models.legal_taxonomy import Jurisdiction, LegalCategory
from app.models.research import Bookmark, ResearchFolder, ResearchNote, SavedResearch
from app.models.uploads import UploadedDocument

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/")
def landing():
    featured_acts = (
        LegalAct.query.filter_by(is_published=True)
        .order_by(LegalAct.is_featured.desc(), LegalAct.year.desc())
        .limit(6)
        .all()
    )
    stats = {
        "acts": LegalAct.query.filter_by(is_published=True).count(),
        "sections": LegalSection.query.count(),
        "jurisdictions": Jurisdiction.query.count(),
        "categories": LegalCategory.query.count(),
    }
    return render_template("dashboard/landing.html", featured_acts=featured_acts, stats=stats)


@dashboard_bp.route("/about")
def about():
    acts_count = LegalAct.query.filter_by(is_published=True).count()
    sections_count = LegalSection.query.count()
    jurisdictions = Jurisdiction.query.order_by(Jurisdiction.level.asc()).all()
    return render_template(
        "dashboard/about.html",
        acts_count=acts_count,
        sections_count=sections_count,
        jurisdictions=jurisdictions,
    )


@dashboard_bp.route("/dashboard")
@login_required
def workspace():
    recent_chats = (
        ChatSession.query.filter_by(user_id=current_user.id)
        .order_by(ChatSession.updated_at.desc())
        .limit(5)
        .all()
    )
    recent_saved = (
        SavedResearch.query.filter_by(user_id=current_user.id)
        .order_by(SavedResearch.created_at.desc())
        .limit(5)
        .all()
    )
    recent_docs = (
        UploadedDocument.query.filter_by(user_id=current_user.id)
        .order_by(UploadedDocument.created_at.desc())
        .limit(5)
        .all()
    )
    recent_bookmarks = (
        Bookmark.query.filter_by(user_id=current_user.id)
        .order_by(Bookmark.created_at.desc())
        .limit(6)
        .all()
    )
    counts = {
        "chats": ChatSession.query.filter_by(user_id=current_user.id).count(),
        "saved": SavedResearch.query.filter_by(user_id=current_user.id).count(),
        "folders": ResearchFolder.query.filter_by(user_id=current_user.id).count(),
        "notes": ResearchNote.query.filter_by(user_id=current_user.id).count(),
        "bookmarks": Bookmark.query.filter_by(user_id=current_user.id).count(),
        "documents": UploadedDocument.query.filter_by(user_id=current_user.id).count(),
        "acts": LegalAct.query.filter_by(is_published=True).count(),
    }
    return render_template(
        "dashboard/workspace.html",
        recent_chats=recent_chats,
        recent_saved=recent_saved,
        recent_docs=recent_docs,
        recent_bookmarks=recent_bookmarks,
        counts=counts,
    )
