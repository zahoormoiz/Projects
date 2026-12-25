#!/bin/sh
set -e

echo "Applying database migrations..."
python -m flask --app run.py db upgrade

echo "Ensuring initial legal corpus & roles are seeded..."
python - <<'EOF'
from app import create_app
from app.models.legal_documents import LegalAct
from scripts.seed_database import seed_all

app = create_app()
with app.app_context():
    if LegalAct.query.count() == 0:
        print("Seeding LegalLens PK initial corpus and 327 benchmark questions...")
        print(seed_all(run_index_rebuild=True))
    else:
        print("Legal corpus already seeded; skipping seed.")
EOF

PORT_NUM="${PORT:-5000}"
echo "Starting Gunicorn on 0.0.0.0:${PORT_NUM}..."
exec gunicorn --bind "0.0.0.0:${PORT_NUM}" --workers "${GUNICORN_WORKERS:-2}" --timeout 120 "run:app"
