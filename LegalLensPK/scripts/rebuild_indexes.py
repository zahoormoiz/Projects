"""CLI script to rebuild BM25 and FAISS dense search indexes."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app import create_app
from app.ai.ingestion.pipeline import rebuild_all_search_indexes

if __name__ == "__main__":
    app = create_app()
    with app.app_context():
        counts = rebuild_all_search_indexes()
        print("Rebuilt indexes:", counts)
