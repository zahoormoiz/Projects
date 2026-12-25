"""Tests for full CRUD across Legal Acts, Sections, Folders, Saved Research, Notes, Bookmarks, and Settings."""
from __future__ import annotations

from app.models.administration import SystemSetting
from app.models.legal_documents import LegalAct, LegalSection
from app.models.legal_taxonomy import Jurisdiction
from app.models.research import Bookmark, ResearchFolder, ResearchNote, SavedResearch


def test_admin_act_and_section_crud(client, login_as):
    login_as("admin@legallens.pk", "Admin@12345")
    fed = Jurisdiction.query.filter_by(code="PK-FED").first()

    # Create Act
    resp = client.post(
        "/admin/acts/create",
        data={
            "title": "The Contract Act, 1872",
            "short_title": "Contract Act 1872",
            "act_number": "Act No. IX of 1872",
            "year": 1872,
            "jurisdiction_id": fed.id,
            "category_id": 0,
            "language": "en",
            "source_url": "https://pakistancode.gov.pk/english/contract-act-1872",
            "source_type": "molj_pk",
            "version_identifier": "CA-1872-V1",
            "amendment_status": "Verified baseline",
            "summary": "Governs formation, performance, and breach of contracts in Pakistan.",
            "is_published": "y",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    act = LegalAct.query.filter_by(short_title="Contract Act 1872").first()
    assert act is not None
    chap = act.current_version.chapters[0]

    # Create Section
    sec_resp = client.post(
        f"/admin/acts/{act.id}/sections/create",
        data={
            "chapter_id": chap.id,
            "section_number": "10",
            "title": "What agreements are contracts",
            "full_text": "All agreements are contracts if they are made by the free consent of parties competent to contract, for a lawful consideration and with a lawful object.",
            "plain_english_summary": "Defines essential elements of a valid contract.",
            "sort_order": 1,
        },
        follow_redirects=True,
    )
    assert sec_resp.status_code == 200
    sec = LegalSection.query.filter_by(act_id=act.id, section_number="10").first()
    assert sec is not None

    # Edit Section
    edit_resp = client.post(
        f"/admin/sections/{sec.id}/edit",
        data={
            "title": "What agreements are valid contracts",
            "full_text": sec.full_text + " Void agreements are excluded.",
            "plain_english_summary": "Updated summary.",
        },
        follow_redirects=True,
    )
    assert edit_resp.status_code == 200
    assert LegalSection.query.get(sec.id).title == "What agreements are valid contracts"

    # Delete Section
    del_sec = client.post(f"/admin/sections/{sec.id}/delete", follow_redirects=True)
    assert del_sec.status_code == 200
    assert LegalSection.query.get(sec.id) is None

    # Delete Act
    del_act = client.post(f"/admin/acts/{act.id}/delete", follow_redirects=True)
    assert del_act.status_code == 200
    assert LegalAct.query.get(act.id) is None


def test_research_workspace_crud_and_export(client, login_as):
    login_as("researcher@legallens.pk", "Research@12345")

    # Create folder
    client.post(
        "/research/folders/create",
        data={"name": "Cybercrime Cases", "color": "#18B6A4"},
        follow_redirects=True,
    )
    folder = ResearchFolder.query.filter_by(name="Cybercrime Cases").first()
    assert folder is not None

    # Rename folder
    client.post(
        f"/research/folders/{folder.id}/rename",
        data={"name": "PECA 2016 Briefs"},
        follow_redirects=True,
    )
    assert ResearchFolder.query.get(folder.id).name == "PECA 2016 Briefs"

    # Create saved research with tags
    client.post(
        "/research/saved/create",
        data={
            "title": "Electronic Fraud Research",
            "folder_id": folder.id,
            "question_text": "What is Section 14 PECA?",
            "summary_text": "Up to 2 years imprisonment or Rs. 10M fine.",
            "citation_snapshot": "PECA 2016 (Section 14)",
            "tags": "cybercrime, peca",
        },
        follow_redirects=True,
    )
    saved = SavedResearch.query.filter_by(title="Electronic Fraud Research").first()
    assert saved is not None
    assert len(saved.tags) == 2

    # Create & edit note
    client.post(
        "/research/notes/create",
        data={
            "title": "Bail Note",
            "folder_id": folder.id,
            "section_id": 0,
            "content": "Check CrPC Section 497 further inquiry rule.",
        },
        follow_redirects=True,
    )
    note = ResearchNote.query.filter_by(title="Bail Note").first()
    assert note is not None
    client.post(
        f"/research/notes/{note.id}/edit",
        data={"title": "CrPC 497 Bail Note", "content": "Updated note content."},
        follow_redirects=True,
    )
    assert ResearchNote.query.get(note.id).title == "CrPC 497 Bail Note"

    # Toggle bookmark
    sec = LegalSection.query.first()
    client.post("/research/bookmarks/toggle", data={"section_id": sec.id}, follow_redirects=True)
    assert Bookmark.query.filter_by(section_id=sec.id).first() is not None

    # Export report
    exp = client.get(f"/research/export?folder_id={folder.id}")
    assert exp.status_code == 200
    assert b"LegalLens PK" in exp.data
    assert b"not a qualified lawyer" in exp.data

    # Delete note & folder
    client.post(f"/research/notes/{note.id}/delete", follow_redirects=True)
    assert ResearchNote.query.get(note.id) is None
    client.post(f"/research/folders/{folder.id}/delete", follow_redirects=True)
    assert ResearchFolder.query.get(folder.id) is None


def test_system_settings_crud(client, login_as):
    login_as("admin@legallens.pk", "Admin@12345")
    resp = client.post(
        "/admin/settings",
        data={
            "key": "max_chat_history",
            "value": "50",
            "value_type": "int",
            "category": "limits",
            "description": "Max messages loaded in chat UI.",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    setting = SystemSetting.query.filter_by(key="max_chat_history").first()
    assert setting is not None and setting.value == "50"

    client.post(f"/admin/settings/{setting.id}/delete", follow_redirects=True)
    assert SystemSetting.query.filter_by(key="max_chat_history").first() is None
