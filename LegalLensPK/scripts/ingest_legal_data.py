"""CLI script to ingest a verified Pakistani legislative PDF into a LegalAct."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app import create_app
from app.ai.ingestion.pipeline import ingest_pdf_into_act
from app.models.legal_documents import LegalAct


def main():
    parser = argparse.ArgumentParser(description="Ingest a PDF into an existing LegalAct.")
    parser.add_argument("--act-id", type=int, required=True, help="Target LegalAct ID")
    parser.add_argument("--pdf-path", type=str, required=True, help="Path to PDF file")
    args = parser.parse_args()

    app = create_app()
    with app.app_context():
        act = LegalAct.query.get(args.act_id)
        if not act:
            print(f"Error: LegalAct id={args.act_id} not found.")
            sys.exit(1)
        log = ingest_pdf_into_act(act, args.pdf_path, rebuild_index=True)
        print(
            f"Ingestion status={log.status}, sections={log.sections_extracted}, "
            f"chunks={log.chunks_created}, duration_ms={log.duration_ms}"
        )


if __name__ == "__main__":
    main()
