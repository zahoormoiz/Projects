"""CLI script to execute all 4 retrieval evaluation experiments on the benchmark dataset."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app import create_app
from app.ai.evaluation.evaluator import run_retrieval_experiments

if __name__ == "__main__":
    app = create_app()
    with app.app_context():
        result = run_retrieval_experiments()
        print(json.dumps(result, indent=2))
