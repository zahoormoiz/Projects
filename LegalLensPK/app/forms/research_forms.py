"""WTForms for Research Workspace (Folders, Saved Research, Bookmarks, Notes)."""
from __future__ import annotations

from flask_wtf import FlaskForm
from wtforms import SelectField, StringField, SubmitField, TextAreaField
from wtforms.validators import URL, DataRequired, Length, Optional


class ResearchFolderForm(FlaskForm):
    name = StringField("Folder Name", validators=[DataRequired(), Length(min=2, max=120)])
    description = StringField("Description", validators=[Optional(), Length(max=255)])
    color = SelectField(
        "Folder Accent",
        choices=[
            ("#18B6A4", "Intelligent Teal"),
            ("#14213D", "Midnight Navy"),
            ("#F4B942", "Amber Gold"),
            ("#64748B", "Slate Gray"),
        ],
        default="#18B6A4",
    )
    submit = SubmitField("Save Folder")


class ResearchNoteForm(FlaskForm):
    title = StringField("Note Title", validators=[DataRequired(), Length(min=2, max=180)])
    folder_id = SelectField("Folder", coerce=int, validators=[Optional()])
    section_id = SelectField("Linked Legal Section (Optional)", coerce=int, validators=[Optional()])
    content = TextAreaField("Legal Research Note", validators=[DataRequired(), Length(min=5, max=10000)])
    submit = SubmitField("Save Note")


class SavedResearchForm(FlaskForm):
    title = StringField("Research Title", validators=[DataRequired(), Length(min=2, max=200)])
    folder_id = SelectField("Research Folder", coerce=int, validators=[Optional()])
    question_text = TextAreaField("Research Question", validators=[Optional(), Length(max=1000)])
    summary_text = TextAreaField("Explanation / Findings", validators=[DataRequired(), Length(min=5)])
    citation_snapshot = StringField("Acts & Sections Cited", validators=[Optional(), Length(max=500)])
    source_url = StringField("Source URL", validators=[Optional(), URL(), Length(max=500)])
    tags = StringField("Tags (comma-separated)", validators=[Optional(), Length(max=200)])
    submit = SubmitField("Save to Workspace")


class BookmarkForm(FlaskForm):
    label = StringField("Bookmark Label", validators=[DataRequired(), Length(min=2, max=160)])
    act_id = SelectField("Legal Act", coerce=int, validators=[Optional()])
    section_id = SelectField("Legal Section", coerce=int, validators=[Optional()])
    submit = SubmitField("Add Bookmark")
