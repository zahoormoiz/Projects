"""Application entry point for LegalLens PK."""
from __future__ import annotations

import os

from app import create_app

app = create_app(os.environ.get("FLASK_ENV", "development"))

if __name__ == "__main__":
    app.run(
        host=os.environ.get("FLASK_RUN_HOST", "127.0.0.1"),
        port=int(os.environ.get("FLASK_RUN_PORT", "5000")),
        debug=app.config.get("DEBUG", True),
        exclude_patterns=["*\\Lib\\*", "*/Lib/*", "*site-packages*", "*.venv*"],
    )
