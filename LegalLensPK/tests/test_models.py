"""Tests for the 40 SQLAlchemy models, constraints, and cascading relationships."""
from __future__ import annotations

import pytest
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import (
    ALL_MODELS,
    LegalAct,
    LegalChunk,
    LegalSection,
    ResearchFolder,
    SavedResearch,
    User,
)


def test_minimum_forty_models_registered(app):
    assert len(ALL_MODELS) >= 40
    assert len(set(ALL_MODELS)) == 40
    table_names = {m.__tablename__ for m in ALL_MODELS}
    assert len(table_names) == 40


def test_unique_email_and_folder_constraints(app):
    dup = User(full_name="Duplicate", email="admin@legallens.pk", password_hash="x")
    db.session.add(dup)
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()

    researcher = User.query.filter_by(email="researcher@legallens.pk").first()
    dup_folder = ResearchFolder(user_id=researcher.id, name="General Research")
    db.session.add(dup_folder)
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_legal_hierarchy_and_relationships(app):
    peca = LegalAct.query.filter_by(short_title="PECA 2016").first()
    assert peca is not None
    assert peca.jurisdiction.level == "federal"
    assert peca.current_version is not None
    assert len(peca.sections) >= 7
    sec14 = LegalSection.query.filter_by(act_id=peca.id, section_number="14").first()
    assert sec14 is not None
    assert len(sec14.chunks) >= 1
    chunk = LegalChunk.query.filter_by(section_id=sec14.id).first()
    assert chunk.embedding_record is not None
    assert len(chunk.source_references) >= 1


def test_folder_cascade_deletes_saved_research(app):
    researcher = User.query.filter_by(email="researcher@legallens.pk").first()
    folder = ResearchFolder(user_id=researcher.id, name="Temp Cascade Folder")
    db.session.add(folder)
    db.session.flush()
    item = SavedResearch(
        user_id=researcher.id,
        folder_id=folder.id,
        title="Cascade Test Item",
        summary_text="Testing cascade delete behavior.",
    )
    db.session.add(item)
    db.session.commit()
    item_id = item.id

    db.session.delete(folder)
    db.session.commit()
    assert db.session.get(SavedResearch, item_id) is None
