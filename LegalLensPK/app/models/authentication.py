"""Module A — Authentication, Roles, Permissions, and Login Activity models."""
from __future__ import annotations

from datetime import datetime, timezone

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db

role_permissions = db.Table(
    "role_permissions",
    db.Column("role_id", db.Integer, db.ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True),
    db.Column(
        "permission_id",
        db.Integer,
        db.ForeignKey("permissions.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)


class User(UserMixin, db.Model):
    """Registered platform user (Student/Researcher, Reviewer, Administrator)."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(180), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    organization = db.Column(db.String(180), nullable=True)
    designation = db.Column(db.String(120), nullable=True)
    bio = db.Column(db.Text, nullable=True)
    preferred_language = db.Column(db.String(20), nullable=False, default="en")
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    is_verified = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
    last_login_at = db.Column(db.DateTime(timezone=True), nullable=True)

    # Relationships
    user_roles = db.relationship(
        "UserRole",
        foreign_keys="UserRole.user_id",
        back_populates="user",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    login_activities = db.relationship(
        "LoginActivity", back_populates="user", cascade="all, delete-orphan"
    )
    chat_sessions = db.relationship(
        "ChatSession", back_populates="user", cascade="all, delete-orphan"
    )
    research_folders = db.relationship(
        "ResearchFolder", back_populates="user", cascade="all, delete-orphan"
    )
    saved_research_items = db.relationship(
        "SavedResearch", back_populates="user", cascade="all, delete-orphan"
    )
    bookmarks = db.relationship(
        "Bookmark", back_populates="user", cascade="all, delete-orphan"
    )
    research_notes = db.relationship(
        "ResearchNote", back_populates="user", cascade="all, delete-orphan"
    )
    research_tags = db.relationship(
        "ResearchTag", back_populates="user", cascade="all, delete-orphan"
    )
    uploaded_documents = db.relationship(
        "UploadedDocument", back_populates="user", cascade="all, delete-orphan"
    )
    answer_feedbacks = db.relationship(
        "AnswerFeedback", back_populates="user", cascade="all, delete-orphan"
    )
    audit_logs = db.relationship("AuditLog", back_populates="user")
    evaluation_reviews = db.relationship(
        "EvaluationResult", foreign_keys="EvaluationResult.reviewer_id", back_populates="reviewer"
    )

    def set_password(self, raw_password: str) -> None:
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password: str) -> bool:
        return check_password_hash(self.password_hash, raw_password)

    @property
    def role_names(self) -> list[str]:
        return [ur.role.name for ur in self.user_roles if ur.role is not None]

    @property
    def primary_role(self) -> Role | None:
        for ur in self.user_roles:
            if ur.is_primary and ur.role is not None:
                return ur.role
        return self.user_roles[0].role if self.user_roles else None

    def has_role(self, *role_names: str) -> bool:
        current = set(self.role_names)
        return any(r in current for r in role_names)

    def has_permission(self, code: str) -> bool:
        if self.has_role("administrator"):
            return True
        for ur in self.user_roles:
            if ur.role and any(p.code == code for p in ur.role.permissions):
                return True
        return False

    def __repr__(self) -> str:
        return f"<User {self.email}>"


class Role(db.Model):
    """System access role (public_visitor, student_researcher, reviewer, administrator)."""

    __tablename__ = "roles"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(64), unique=True, nullable=False, index=True)
    display_name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.String(255), nullable=True)
    is_system = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    user_roles = db.relationship("UserRole", back_populates="role", cascade="all, delete-orphan")
    permissions = db.relationship(
        "Permission", secondary=role_permissions, back_populates="roles", lazy="selectin"
    )

    def __repr__(self) -> str:
        return f"<Role {self.name}>"


class Permission(db.Model):
    """Granular permission attached to roles."""

    __tablename__ = "permissions"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(80), unique=True, nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)
    module = db.Column(db.String(60), nullable=False, index=True)
    description = db.Column(db.String(255), nullable=True)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    roles = db.relationship("Role", secondary=role_permissions, back_populates="permissions")

    def __repr__(self) -> str:
        return f"<Permission {self.code}>"


class UserRole(db.Model):
    """Associates users with roles and tracks assignment metadata."""

    __tablename__ = "user_roles"
    __table_args__ = (db.UniqueConstraint("user_id", "role_id", name="uq_user_role_pair"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role_id = db.Column(
        db.Integer, db.ForeignKey("roles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    assigned_by = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    is_primary = db.Column(db.Boolean, nullable=False, default=True)
    assigned_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    user = db.relationship("User", foreign_keys=[user_id], back_populates="user_roles")
    role = db.relationship("Role", back_populates="user_roles")
    assigner = db.relationship("User", foreign_keys=[assigned_by])

    def __repr__(self) -> str:
        return f"<UserRole user={self.user_id} role={self.role_id}>"


class LoginActivity(db.Model):
    """Tracks authentication successes, failures, and sign-outs."""

    __tablename__ = "login_activities"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    email_attempted = db.Column(db.String(180), nullable=False, index=True)
    ip_address = db.Column(db.String(64), nullable=True)
    user_agent = db.Column(db.String(255), nullable=True)
    status = db.Column(db.String(32), nullable=False, default="success", index=True)
    failure_reason = db.Column(db.String(180), nullable=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )

    user = db.relationship("User", back_populates="login_activities")

    def __repr__(self) -> str:
        return f"<LoginActivity {self.email_attempted} ({self.status})>"
