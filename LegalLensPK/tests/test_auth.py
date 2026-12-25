"""Tests for Authentication, Registration, Role Permissions, and Ownership Isolation."""
from __future__ import annotations

from app.models.authentication import LoginActivity, User
from app.models.chat import ChatSession
from app.extensions import db


def test_registration_login_logout_flow(client):
    resp = client.post(
        "/auth/register",
        data={
            "full_name": "Bilal Ahmed",
            "email": "bilal@law.edu.pk",
            "organization": "Punjab University Law College",
            "designation": "LLB Student",
            "preferred_language": "roman_ur",
            "password": "Password123!",
            "confirm_password": "Password123!",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"Bilal Ahmed" in resp.data

    user = User.query.filter_by(email="bilal@law.edu.pk").first()
    assert user is not None
    assert user.has_role("student_researcher")

    # Logout via POST
    resp_out = client.post("/auth/logout", follow_redirects=True)
    assert resp_out.status_code == 200
    assert b"signed out" in resp_out.data

    # Invalid login
    resp_bad = client.post(
        "/auth/login",
        data={"email": "bilal@law.edu.pk", "password": "WrongPassword"},
    )
    assert resp_bad.status_code == 401
    assert LoginActivity.query.filter_by(email_attempted="bilal@law.edu.pk", status="failed").count() == 1


def test_profile_and_password_change(client, login_as):
    login_as("researcher@legallens.pk", "Research@12345")
    resp = client.post(
        "/auth/profile",
        data={
            "full_name": "Hamza Raza Updated",
            "organization": "LUMS Law",
            "designation": "Research Associate",
            "preferred_language": "ur",
            "bio": "Criminal procedure research.",
            "submit": "Save Profile",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"Profile settings saved" in resp.data

    pw_resp = client.post(
        "/auth/password",
        data={
            "current_password": "Research@12345",
            "new_password": "NewPassword@99",
            "confirm_new_password": "NewPassword@99",
        },
        follow_redirects=True,
    )
    assert pw_resp.status_code == 200
    assert b"password has been updated" in pw_resp.data


def test_admin_and_evaluation_role_restrictions(client, login_as):
    # Anonymous user redirected to login
    assert client.get("/admin/").status_code == 302
    assert client.get("/evaluation/").status_code == 302

    # Student researcher receives 403 on admin & evaluation
    login_as("researcher@legallens.pk", "Research@12345")
    assert client.get("/admin/").status_code == 403
    assert client.get("/evaluation/").status_code == 403

    # Reviewer can access evaluation, not admin
    client.post("/auth/logout")
    login_as("reviewer@legallens.pk", "Reviewer@12345")
    assert client.get("/evaluation/").status_code == 200
    assert client.get("/admin/").status_code == 403

    # Admin can access both
    client.post("/auth/logout")
    login_as("admin@legallens.pk", "Admin@12345")
    assert client.get("/admin/").status_code == 200
    assert client.get("/evaluation/").status_code == 200


def test_cross_user_chat_ownership_blocked(client, login_as):
    admin = User.query.filter_by(email="admin@legallens.pk").first()
    private_chat = ChatSession(user_id=admin.id, title="Admin Confidential Query")
    db.session.add(private_chat)
    db.session.commit()

    login_as("researcher@legallens.pk", "Research@12345")
    assert client.get(f"/chat/session/{private_chat.id}").status_code == 403
    assert client.post(f"/chat/session/{private_chat.id}/delete").status_code == 403


def test_login_hides_demo_accounts_in_production_and_rate_limits(app, client):
    app.config["DEBUG"] = False
    login_page = client.get("/auth/login")
    assert login_page.status_code == 200
    assert b"Demo Accounts" not in login_page.data
    assert b"Admin@12345" not in login_page.data

    for _ in range(10):
        resp = client.post(
            "/auth/login",
            data={"email": "attacker@example.com", "password": "wrong"},
        )
        assert resp.status_code == 401

    locked = client.post(
        "/auth/login",
        data={"email": "attacker@example.com", "password": "wrong"},
    )
    assert locked.status_code == 429
