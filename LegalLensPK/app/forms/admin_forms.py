"""WTForms for Administration, System Settings, User Roles, and Evaluation Questions."""
from __future__ import annotations

from flask_wtf import FlaskForm
from wtforms import BooleanField, SelectField, StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Length, Optional


class EvaluationQuestionForm(FlaskForm):
    question_text = TextAreaField("Evaluation Question", validators=[DataRequired(), Length(min=5, max=1000)])
    language = SelectField(
        "Language",
        choices=[("en", "English"), ("ur", "Urdu"), ("roman_ur", "Roman Urdu")],
        default="en",
    )
    question_type = SelectField(
        "Question Category",
        choices=[
            ("simple", "Simple"),
            ("complex", "Complex"),
            ("exact_section", "Exact Section"),
            ("semantic", "Semantic"),
            ("unanswerable", "Unanswerable / Out-of-Scope"),
        ],
        default="semantic",
    )
    expected_act_id = SelectField("Expected Act", coerce=int, validators=[Optional()])
    expected_section_id = SelectField("Expected Section", coerce=int, validators=[Optional()])
    expected_evidence = TextAreaField("Expected Statutory Evidence", validators=[Optional(), Length(max=2000)])
    is_answerable = BooleanField("Answerable from Corpus", default=True)
    difficulty = SelectField(
        "Difficulty",
        choices=[("easy", "Easy"), ("medium", "Medium"), ("hard", "Hard")],
        default="medium",
    )
    reviewer_status = SelectField(
        "Reviewer Status",
        choices=[("pending", "Pending"), ("approved", "Approved"), ("needs_revision", "Needs Revision")],
        default="approved",
    )
    submit = SubmitField("Save Evaluation Question")


class SystemSettingForm(FlaskForm):
    key = StringField("Setting Key", validators=[DataRequired(), Length(min=2, max=100)])
    value = TextAreaField("Setting Value", validators=[DataRequired(), Length(min=1, max=2000)])
    value_type = SelectField(
        "Type",
        choices=[("string", "String"), ("int", "Integer"), ("float", "Float"), ("bool", "Boolean"), ("json", "JSON")],
        default="string",
    )
    category = SelectField(
        "Category",
        choices=[("general", "General"), ("ai_rag", "AI & RAG"), ("security", "Security"), ("limits", "Limits")],
        default="general",
    )
    description = StringField("Description", validators=[Optional(), Length(max=255)])
    is_public = BooleanField("Expose to Public Status", default=False)
    submit = SubmitField("Save Setting")
