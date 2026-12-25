"""Tests for public, workspace, admin, evaluation, and error HTTP routes."""
from __future__ import annotations

from app.models.legal_documents import LegalAct, LegalSection


def test_public_pages_render(client):
    assert client.get("/").status_code == 200
    assert client.get("/about").status_code == 200
    assert client.get("/legal/library").status_code == 200
    assert client.get("/legal/search?q=online+fraud").status_code == 200

    peca = LegalAct.query.filter_by(short_title="PECA 2016").first()
    assert client.get(f"/legal/acts/{peca.id}").status_code == 200

    sec = LegalSection.query.filter_by(act_id=peca.id, section_number="14").first()
    assert client.get(f"/legal/sections/{sec.id}").status_code == 200


def test_authenticated_workspace_pages_render(client, login_as):
    login_as("researcher@legallens.pk", "Research@12345")
    assert client.get("/dashboard").status_code == 200
    assert client.get("/chat/", follow_redirects=True).status_code == 200
    assert client.get("/research/saved").status_code == 200
    assert client.get("/research/history").status_code == 200
    assert client.get("/documents/").status_code == 200
    assert client.get("/auth/profile").status_code == 200


def test_admin_pages_render(client, login_as):
    login_as("admin@legallens.pk", "Admin@12345")
    dash = client.get("/admin/")
    assert dash.status_code == 200
    assert b"Administration Command Center" in dash.data
    assert b"sectionsPerActChart" in dash.data

    assert client.get("/admin/legal-data").status_code == 200
    assert client.get("/admin/users?role=reviewer").status_code == 200
    assert client.get("/admin/settings").status_code == 200
    assert client.get("/evaluation/").status_code == 200

    csv_resp = client.get("/admin/audit-logs/export")
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.content_type
    assert b"Timestamp (UTC)" in csv_resp.data


def test_error_handlers_404_405(client):
    resp_404 = client.get("/non-existent-legal-route")
    assert resp_404.status_code == 404
    assert b"Legal Record Not Found" in resp_404.data

    # GET on a POST-only logout route triggers 405
    resp_405 = client.get("/auth/logout")
    assert resp_405.status_code == 405
    assert b"Method Not Allowed" in resp_405.data
