"""WTForms for Legal Acts, Chapters, Sections, Categories, Keywords, Collections, and Search."""
from __future__ import annotations

from datetime import datetime

from flask_wtf import FlaskForm
from wtforms import (
    BooleanField,
    IntegerField,
    SelectField,
    StringField,
    SubmitField,
    TextAreaField,
)
from wtforms.validators import URL, DataRequired, Length, NumberRange, Optional, ValidationError


class LegalActForm(FlaskForm):
    title = StringField("Act Full Title", validators=[DataRequired(), Length(min=4, max=255)])
    short_title = StringField("Short Title / Abbreviation", validators=[DataRequired(), Length(min=2, max=120)])
    act_number = StringField("Act / Ordinance Number", validators=[Optional(), Length(max=80)])
    year = IntegerField(
        "Enactment Year",
        validators=[DataRequired(), NumberRange(min=1850, max=datetime.now().year + 1)],
    )
    jurisdiction_id = SelectField("Jurisdiction", coerce=int, validators=[DataRequired()])
    category_id = SelectField("Primary Legal Category", coerce=int, validators=[Optional()])
    language = SelectField(
        "Primary Language",
        choices=[("en", "English"), ("ur", "Urdu"), ("bilingual", "Bilingual (EN/UR)")],
        default="en",
    )
    source_url = StringField("Official Source URL", validators=[DataRequired(), URL(), Length(max=500)])
    source_type = SelectField(
        "Source Authority Type",
        choices=[
            ("official_gazette", "Official Gazette of Pakistan"),
            ("molj_pk", "Ministry of Law & Justice (Pakistan Code)"),
            ("parliament_pk", "Parliament / National Assembly of Pakistan"),
            ("provincial_assembly", "Provincial Assembly Portal"),
            ("verified_compendium", "Verified Legislative Compendium"),
        ],
    )
    version_identifier = StringField(
        "Version Identifier", validators=[DataRequired(), Length(min=2, max=80)]
    )
    amendment_status = StringField(
        "Amendment Status", validators=[DataRequired(), Length(max=120)], default="Verified baseline"
    )
    summary = TextAreaField("Overview / Legislative Scope", validators=[Optional(), Length(max=2000)])
    is_published = BooleanField("Published in Public Library", default=True)
    is_featured = BooleanField("Feature on Landing & Library", default=False)
    submit = SubmitField("Save Legal Act")


class LegalChapterForm(FlaskForm):
    chapter_number = StringField("Chapter / Part Number", validators=[DataRequired(), Length(max=40)])
    title = StringField("Chapter Title", validators=[DataRequired(), Length(max=255)])
    sort_order = IntegerField("Sort Order", validators=[DataRequired(), NumberRange(min=1, max=999)], default=1)
    summary = TextAreaField("Chapter Summary", validators=[Optional(), Length(max=1000)])
    submit = SubmitField("Save Chapter")


class LegalSectionForm(FlaskForm):
    chapter_id = SelectField("Chapter / Part", coerce=int, validators=[DataRequired()])
    section_number = StringField("Section / Article Number", validators=[DataRequired(), Length(max=40)])
    title = StringField("Section Heading", validators=[DataRequired(), Length(min=2, max=255)])
    full_text = TextAreaField("Official Statutory Text", validators=[DataRequired(), Length(min=10)])
    plain_english_summary = TextAreaField("Plain-Language Summary", validators=[Optional(), Length(max=2500)])
    urdu_summary = TextAreaField("Urdu Summary (اردو خلاصہ)", validators=[Optional(), Length(max=2500)])
    penalty_summary = StringField("Penalty / Punishment Summary", validators=[Optional(), Length(max=255)])
    sort_order = IntegerField("Sort Order", validators=[DataRequired(), NumberRange(min=1, max=5000)], default=1)
    submit = SubmitField("Save Section")


class LegalSearchForm(FlaskForm):
    q = StringField("Search Query", validators=[Optional(), Length(max=300)])
    jurisdiction_id = SelectField("Jurisdiction", coerce=int, validators=[Optional()])
    category_id = SelectField("Category", coerce=int, validators=[Optional()])
    year = IntegerField(
        "Year", validators=[Optional(), NumberRange(min=1850, max=datetime.now().year + 1)]
    )
    mode = SelectField(
        "Search Mode",
        choices=[
            ("hybrid_rerank", "AI Hybrid + Reranking (English / Urdu / Roman Urdu)"),
            ("hybrid_rrf", "Hybrid RRF (BM25 + Dense)"),
            ("bm25_only", "BM25 Keyword Retrieval"),
            ("dense_only", "Dense Semantic Vector Search"),
            ("sql_keyword", "Direct Statutory Keyword Filter"),
        ],
        default="hybrid_rerank",
    )
    submit = SubmitField("Search Laws")


class LegalCategoryForm(FlaskForm):
    name = StringField("Category Name", validators=[DataRequired(), Length(min=2, max=100)])
    description = StringField("Description", validators=[Optional(), Length(max=300)])
    icon = StringField("Bootstrap Icon Class", validators=[Optional(), Length(max=60)], default="bi-book")
    submit = SubmitField("Save Category")


class LegalKeywordForm(FlaskForm):
    term = StringField("Keyword / Legal Term", validators=[DataRequired(), Length(min=2, max=120)])
    language = SelectField(
        "Language",
        choices=[("en", "English"), ("ur", "Urdu"), ("roman_ur", "Roman Urdu")],
        default="en",
    )
    normalized_term = StringField("English Normalized Equivalent", validators=[DataRequired(), Length(max=120)])
    category_id = SelectField("Category", coerce=int, validators=[Optional()])
    submit = SubmitField("Save Keyword")


class LegalCollectionForm(FlaskForm):
    name = StringField("Collection Name", validators=[DataRequired(), Length(min=2, max=120)])
    description = TextAreaField("Collection Description", validators=[Optional(), Length(max=1000)])
    is_public = BooleanField("Publicly Visible", default=True)
    submit = SubmitField("Save Collection")
