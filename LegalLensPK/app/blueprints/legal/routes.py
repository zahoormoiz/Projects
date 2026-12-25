"""Legal Blueprint: Public Legal Library, Act Detail, Section Viewer, and Advanced Hybrid Search."""
from __future__ import annotations

from flask import Blueprint, current_app, render_template, request
from flask_login import current_user

from app.ai.retrieval.hybrid_retriever import HybridRetriever
from app.forms.legal_forms import LegalSearchForm
from app.models.legal_documents import LegalAct, LegalSection
from app.models.legal_taxonomy import Jurisdiction, LegalCategory, LegalCollection, LegalKeyword
from app.models.research import Bookmark
from app.services.legal_service import get_act_hierarchy, search_legal_library

legal_bp = Blueprint("legal", __name__, url_prefix="/legal")


@legal_bp.route("/library")
def library():
    q = (request.args.get("q") or "").strip()
    jurisdiction_id = request.args.get("jurisdiction_id", type=int)
    category_id = request.args.get("category_id", type=int)
    year = request.args.get("year", type=int)

    acts, matching_sections = search_legal_library(
        query=q,
        jurisdiction_id=jurisdiction_id,
        category_id=category_id,
        year=year,
        published_only=True,
    )
    jurisdictions = Jurisdiction.query.order_by(Jurisdiction.level.asc(), Jurisdiction.name.asc()).all()
    categories = LegalCategory.query.order_by(LegalCategory.sort_order.asc()).all()
    collections = LegalCollection.query.filter_by(is_public=True).all()

    return render_template(
        "legal/library.html",
        acts=acts,
        matching_sections=matching_sections,
        jurisdictions=jurisdictions,
        categories=categories,
        collections=collections,
        filters={
            "q": q,
            "jurisdiction_id": jurisdiction_id,
            "category_id": category_id,
            "year": year,
        },
    )


@legal_bp.route("/acts/<int:act_id>")
def act_detail(act_id: int):
    act = LegalAct.query.filter_by(id=act_id, is_published=True).first_or_404()
    hierarchy = get_act_hierarchy(act)
    is_bookmarked = False
    if current_user.is_authenticated:
        is_bookmarked = (
            Bookmark.query.filter_by(user_id=current_user.id, act_id=act.id, section_id=None).first()
            is not None
        )
    return render_template(
        "legal/act_detail.html",
        act=act,
        hierarchy=hierarchy,
        is_bookmarked=is_bookmarked,
    )


@legal_bp.route("/sections/<int:section_id>")
def section_detail(section_id: int):
    section = LegalSection.query.get_or_404(section_id)
    if not section.act.is_published and not (
        current_user.is_authenticated and current_user.has_role("administrator", "reviewer")
    ):
        from flask import abort

        abort(404)

    # Neighboring sections for quick navigation
    siblings = (
        LegalSection.query.filter_by(chapter_id=section.chapter_id)
        .order_by(LegalSection.sort_order.asc())
        .all()
    )
    prev_sec, next_sec = None, None
    for idx, s in enumerate(siblings):
        if s.id == section.id:
            if idx > 0:
                prev_sec = siblings[idx - 1]
            if idx + 1 < len(siblings):
                next_sec = siblings[idx + 1]
            break

    is_bookmarked = False
    if current_user.is_authenticated:
        is_bookmarked = (
            Bookmark.query.filter_by(user_id=current_user.id, section_id=section.id).first()
            is not None
        )

    return render_template(
        "legal/section_detail.html",
        section=section,
        act=section.act,
        chapter=section.chapter,
        prev_sec=prev_sec,
        next_sec=next_sec,
        is_bookmarked=is_bookmarked,
    )


@legal_bp.route("/search", methods=["GET", "POST"])
def advanced_search():
    form = LegalSearchForm(request.args if request.method == "GET" else request.form)
    jurisdictions = Jurisdiction.query.order_by(Jurisdiction.name.asc()).all()
    categories = LegalCategory.query.order_by(LegalCategory.name.asc()).all()
    form.jurisdiction_id.choices = [(0, "All Jurisdictions")] + [(j.id, j.name) for j in jurisdictions]
    form.category_id.choices = [(0, "All Categories")] + [(c.id, c.name) for c in categories]

    q = (request.values.get("q") or "").strip()
    mode = request.values.get("mode") or "hybrid_rerank"
    jur_id = request.values.get("jurisdiction_id", type=int) or None
    cat_id = request.values.get("category_id", type=int) or None
    year = request.values.get("year", type=int) or None

    ai_results = []
    retrieval_meta = None
    sql_acts = []
    sql_sections = []

    if q or jur_id or cat_id or year:
        if q and mode != "sql_keyword":
            retriever = HybridRetriever(index_dir=current_app.config.get("INDEX_FOLDER"))
            out = retriever.retrieve(query=q, mode=mode, final_top_k=12)
            retrieval_meta = out
            for cand in out.candidates:
                act = LegalAct.query.get(cand.act_id)
                if jur_id and act and act.jurisdiction_id != jur_id:
                    continue
                if cat_id and act and not any(ac.category_id == cat_id for ac in act.act_categories):
                    continue
                if year and act and act.year != year:
                    continue
                ai_results.append(cand)
        else:
            sql_acts, sql_sections = search_legal_library(
                query=q,
                jurisdiction_id=jur_id,
                category_id=cat_id,
                year=year,
                published_only=True,
            )

    keywords = LegalKeyword.query.order_by(LegalKeyword.language.asc(), LegalKeyword.term.asc()).limit(24).all()

    return render_template(
        "legal/advanced_search.html",
        form=form,
        query_text=q,
        mode=mode,
        ai_results=ai_results,
        retrieval_meta=retrieval_meta,
        sql_acts=sql_acts,
        sql_sections=sql_sections,
        keywords=keywords,
    )
