"""Authentication and Role-Based Access Control (RBAC) helpers."""
from __future__ import annotations

from datetime import datetime, timezone
from functools import wraps

from flask import abort, flash, redirect, request, url_for
from flask_login import current_user, login_required

from app.extensions import db
from app.models.authentication import LoginActivity, Role, User, UserRole
from app.services.audit_service import record_audit_log


def roles_required(*role_names: str):
    """Decorator enforcing that current_user is authenticated and holds one of role_names."""

    def decorator(fn):
        @wraps(fn)
        @login_required
        def wrapper(*args, **kwargs):
            if not current_user.is_active:
                abort(403)
            if not current_user.has_role(*role_names):
                abort(403)
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def register_user(
    full_name: str,
    email: str,
    password: str,
    organization: str = "",
    designation: str = "",
    preferred_language: str = "en",
    role_name: str = "student_researcher",
) -> User:
    """Create a new User with hashed password, default role, and default ResearchFolder."""
    from app.models.research import ResearchFolder

    user = User(
        full_name=full_name.strip(),
        email=email.strip().lower(),
        organization=organization.strip() or None,
        designation=designation.strip() or None,
        preferred_language=preferred_language or "en",
        is_active=True,
        is_verified=True,
    )
    user.set_password(password)
    db.session.add(user)
    db.session.flush()

    role = Role.query.filter_by(name=role_name).first()
    if role is not None:
        db.session.add(UserRole(user_id=user.id, role_id=role.id, is_primary=True))

    db.session.add(
        ResearchFolder(
            user_id=user.id,
            name="General Research",
            description="Default workspace folder for saved Pakistani legal research.",
            color="#18B6A4",
        )
    )
    record_audit_log(
        action="user_registered",
        entity_type="User",
        entity_id=user.id,
        user_id=user.id,
        details={"email": user.email, "role": role_name},
    )
    db.session.commit()
    return user


def log_login_event(
    email_attempted: str,
    status: str,
    user: User | None = None,
    failure_reason: str | None = None,
) -> None:
    ip_addr = None
    ua = None
    try:
        ip_addr = request.headers.get("X-Forwarded-For", request.remote_addr)
        ua = (request.headers.get("User-Agent") or "")[:250]
    except RuntimeError:
        pass

    if user is not None and status == "success":
        user.last_login_at = datetime.now(timezone.utc)

    db.session.add(
        LoginActivity(
            user_id=user.id if user else None,
            email_attempted=email_attempted.lower().strip(),
            ip_address=ip_addr,
            user_agent=ua,
            status=status,
            failure_reason=failure_reason,
        )
    )
    db.session.commit()
