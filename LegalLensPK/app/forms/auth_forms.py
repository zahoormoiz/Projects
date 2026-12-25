"""WTForms for user registration, login, profile updates, and password changes."""
from __future__ import annotations

from flask_wtf import FlaskForm
from wtforms import PasswordField, SelectField, StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Email, EqualTo, Length, ValidationError

from app.models.authentication import User


class RegistrationForm(FlaskForm):
    full_name = StringField(
        "Full Name",
        validators=[DataRequired(), Length(min=2, max=120)],
    )
    email = StringField(
        "Email Address",
        validators=[DataRequired(), Email(), Length(max=180)],
    )
    organization = StringField(
        "University / Law Firm / Organization",
        validators=[Length(max=180)],
    )
    designation = StringField(
        "Role / Designation (e.g. LLB Student, Advocate)",
        validators=[Length(max=120)],
    )
    preferred_language = SelectField(
        "Preferred Language",
        choices=[("en", "English"), ("ur", "Urdu (اردو)"), ("roman_ur", "Roman Urdu")],
        default="en",
    )
    password = PasswordField(
        "Password",
        validators=[DataRequired(), Length(min=8, max=128)],
    )
    confirm_password = PasswordField(
        "Confirm Password",
        validators=[
            DataRequired(),
            EqualTo("password", message="Passwords must match."),
        ],
    )
    submit = SubmitField("Create Account")

    def validate_email(self, field):
        existing = User.query.filter_by(email=field.data.strip().lower()).first()
        if existing is not None:
            raise ValidationError("An account with this email address already exists.")


class LoginForm(FlaskForm):
    email = StringField(
        "Email Address",
        validators=[DataRequired(), Email(), Length(max=180)],
    )
    password = PasswordField(
        "Password",
        validators=[DataRequired(), Length(min=1, max=128)],
    )
    submit = SubmitField("Sign In")


class ProfileForm(FlaskForm):
    full_name = StringField(
        "Full Name",
        validators=[DataRequired(), Length(min=2, max=120)],
    )
    organization = StringField(
        "Organization / University",
        validators=[Length(max=180)],
    )
    designation = StringField(
        "Designation",
        validators=[Length(max=120)],
    )
    preferred_language = SelectField(
        "Preferred AI Language",
        choices=[("en", "English"), ("ur", "Urdu (اردو)"), ("roman_ur", "Roman Urdu")],
    )
    bio = TextAreaField("Research Focus / Bio", validators=[Length(max=600)])
    submit = SubmitField("Save Profile")


class PasswordChangeForm(FlaskForm):
    current_password = PasswordField(
        "Current Password",
        validators=[DataRequired()],
    )
    new_password = PasswordField(
        "New Password",
        validators=[DataRequired(), Length(min=8, max=128)],
    )
    confirm_new_password = PasswordField(
        "Confirm New Password",
        validators=[
            DataRequired(),
            EqualTo("new_password", message="New passwords must match."),
        ],
    )
    submit = SubmitField("Update Password")
