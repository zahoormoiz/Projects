"""Pytest fixtures for LegalLens PK."""
from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

import pytest

from app import create_app
from app.extensions import db
from scripts.seed_database import seed_all


@pytest.fixture()
def app():
    tmp_dir = Path(tempfile.mkdtemp(prefix="legallens_test_"))
    app = create_app("testing")
    app.config.update(
        UPLOAD_FOLDER=str(tmp_dir / "uploads"),
        INDEX_FOLDER=str(tmp_dir / "indexes"),
        ENABLE_LOCAL_TRANSFORMERS=False,
        WTF_CSRF_ENABLED=False,
    )
    (tmp_dir / "uploads").mkdir(parents=True, exist_ok=True)
    (tmp_dir / "indexes").mkdir(parents=True, exist_ok=True)

    with app.app_context():
        db.create_all()
        seed_all(run_index_rebuild=True)
        yield app
        db.session.remove()
        db.drop_all()

    shutil.rmtree(tmp_dir, ignore_errors=True)


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def login_as(client):
    def _login(email: str, password: str):
        return client.post(
            "/auth/login",
            data={"email": email, "password": password},
            follow_redirects=True,
        )

    return _login
