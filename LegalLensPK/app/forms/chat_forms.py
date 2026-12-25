"""WTForms for AI Legal Chat and Answer Feedback."""
from __future__ import annotations

from flask_wtf import FlaskForm
from wtforms import BooleanField, IntegerField, SelectField, StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Length, NumberRange, Optional


class ChatQuestionForm(FlaskForm):
    question = TextAreaField(
        "Ask a Pakistani Legal Question (English, Urdu, or Roman Urdu)",
        validators=[
            DataRequired(message="Please enter a legal question."),
            Length(min=4, max=1000, message="Question must be between 4 and 1000 characters."),
        ],
    )
    language = SelectField(
        "Response Language",
        choices=[
            ("auto", "Auto-Detect (English / Urdu / Roman Urdu)"),
            ("en", "English"),
            ("ur", "Urdu (اردو)"),
            ("roman_ur", "Roman Urdu"),
        ],
        default="auto",
    )
    act_id = SelectField("Focus on Specific Act (Optional)", coerce=int, validators=[Optional()])
    submit = SubmitField("Ask LegalLens AI")


class AnswerFeedbackForm(FlaskForm):
    rating = IntegerField("Rating (1-5)", validators=[DataRequired(), NumberRange(min=1, max=5)], default=5)
    is_helpful = BooleanField("Answer was helpful", default=True)
    citation_accurate = BooleanField("Citations matched official statutes", default=True)
    comment = TextAreaField("Reviewer / User Notes", validators=[Optional(), Length(max=600)])
    submit = SubmitField("Submit Feedback")
