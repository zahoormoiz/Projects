"""WTForms for private PDF document uploads and document-scoped Q&A."""
from __future__ import annotations

from flask_wtf import FlaskForm
from flask_wtf.file import FileAllowed, FileField, FileRequired
from wtforms import StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Length, Optional


class DocumentUploadForm(FlaskForm):
    title = StringField("Document Title", validators=[DataRequired(), Length(min=2, max=200)])
    description = StringField("Description / Case Reference", validators=[Optional(), Length(max=500)])
    pdf_file = FileField(
        "Select Legal PDF (Max 16 MB)",
        validators=[
            FileRequired(message="Please choose a PDF file to upload."),
            FileAllowed(["pdf"], message="Only PDF documents (.pdf) are allowed."),
        ],
    )
    submit = SubmitField("Upload & Analyze PDF")


class DocumentQuestionForm(FlaskForm):
    question = TextAreaField(
        "Ask a question about this uploaded document",
        validators=[DataRequired(), Length(min=3, max=800)],
    )
    submit = SubmitField("Ask Document AI")
