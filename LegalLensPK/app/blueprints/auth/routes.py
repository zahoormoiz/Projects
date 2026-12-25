"""Auth Blueprint: Registration, Login, Logout, Profile, and Password Change."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from app.extensions import db
from app.forms.auth_forms import (
    LoginForm,
    PasswordChangeForm,
    ProfileForm,
    RegistrationForm,
)
from app.models.authentication import LoginActivity, User
from app.services.audit_service import record_audit_log
from app.services.auth_service import log_login_event, register_user

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


def _is_safe_redirect(target: str | None) -> bool:
    if not target:
        return False
    parsed = urlparse(target)
    return not parsed.netloc and not parsed.scheme and target.startswith("/")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.workspace"))

    form = RegistrationForm()
    if form.validate_on_submit():
        try:
            user = register_user(
                full_name=form.full_name.data,
                email=form.email.data,
                password=form.password.data,
                organization=form.organization.data or "",
                designation=form.designation.data or "",
                preferred_language=form.preferred_language.data,
            )
            login_user(user)
            log_login_event(user.email, "success", user=user)
            flash("Welcome to LegalLens PK! Your research workspace is ready.", "success")
            return redirect(url_for("dashboard.workspace"))
        except Exception as exc:
            db.session.rollback()
            flash(f"Registration failed: {exc}", "danger")

    return render_template("auth/register.html", form=form)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.workspace"))

    form = LoginForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        window_start = datetime.now(timezone.utc) - timedelta(minutes=15)
        recent_failures = LoginActivity.query.filter(
            LoginActivity.email_attempted == email,
            LoginActivity.status == "failed",
            LoginActivity.created_at >= window_start,
        ).count()
        if recent_failures >= 10:
            flash("Too many failed login attempts. Please wait 15 minutes before trying again.", "danger")
            return render_template("auth/login.html", form=form), 429

        user = User.query.filter_by(email=email).first()
        if user is None or not user.check_password(form.password.data):
            log_login_event(email, "failed", user=user, failure_reason="Invalid credentials")
            flash("Invalid email address or password.", "danger")
            return render_template("auth/login.html", form=form), 401

        if not user.is_active:
            log_login_event(email, "failed", user=user, failure_reason="Account disabled")
            flash("This account has been deactivated by an administrator.", "danger")
            return render_template("auth/login.html", form=form), 403

        login_user(user, remember=True)
        log_login_event(email, "success", user=user)
        flash(f"Welcome back, {user.full_name}.", "success")

        next_url = request.args.get("next")
        if _is_safe_redirect(next_url):
            return redirect(next_url)
        return redirect(url_for("dashboard.workspace"))

    return render_template("auth/login.html", form=form)


@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    email = current_user.email
    uid = current_user.id
    log_login_event(email, "logout", user=current_user)
    record_audit_log("user_logout", "User", uid, user_id=uid, commit=True)
    logout_user()
    flash("You have been signed out safely.", "info")
    return redirect(url_for("dashboard.landing"))


@auth_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    profile_form = ProfileForm(obj=current_user)
    password_form = PasswordChangeForm()

    if "submit" in request.form and profile_form.validate_on_submit():
        try:
            current_user.full_name = profile_form.full_name.data.strip()
            current_user.organization = (profile_form.organization.data or "").strip() or None
            current_user.designation = (profile_form.designation.data or "").strip() or None
            current_user.preferred_language = profile_form.preferred_language.data
            current_user.bio = (profile_form.bio.data or "").strip() or None
            record_audit_log("profile_updated", "User", current_user.id, user_id=current_user.id)
            db.session.commit()
            flash("Profile settings saved.", "success")
            return redirect(url_for("auth.profile"))
        except Exception as exc:
            db.session.rollback()
            flash(f"Could not update profile: {exc}", "danger")

    recent_logins = (
        LoginActivity.query.filter_by(user_id=current_user.id)
        .order_by(LoginActivity.created_at.desc())
        .limit(10)
        .all()
    )
    return render_template(
        "auth/profile.html",
        profile_form=profile_form,
        password_form=password_form,
        recent_logins=recent_logins,
    )


@auth_bp.route("/password", methods=["POST"])
@login_required
def change_password():
    password_form = PasswordChangeForm()
    profile_form = ProfileForm(obj=current_user)
    if password_form.validate_on_submit():
        if not current_user.check_password(password_form.current_password.data):
            flash("Current password is incorrect.", "danger")
            return redirect(url_for("auth.profile"))
        current_user.set_password(password_form.new_password.data)
        record_audit_log("password_changed", "User", current_user.id, user_id=current_user.id)
        db.session.commit()
        flash("Your password has been updated.", "success")
        return redirect(url_for("auth.profile"))

    for field_errors in password_form.errors.values():
        for err in field_errors:
            flash(err, "danger")
    return redirect(url_for("auth.profile"))
