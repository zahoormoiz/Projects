"""Flask Application Factory for LegalLens PK."""
from __future__ import annotations

import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template
from werkzeug.middleware.proxy_fix import ProxyFix

from app.config import CONFIG_MAP
from app.extensions import csrf, db, login_manager, migrate


def create_app(config_name: str | None = None) -> Flask:
    """Create and configure a Flask application instance."""
    load_dotenv()

    env_name = config_name or os.environ.get("FLASK_ENV", "development")
    cfg_cls = CONFIG_MAP.get(env_name, CONFIG_MAP["development"])

    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.config.from_object(cfg_cls)

    if env_name == "production":
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)
        if app.config.get("SECRET_KEY") == "dev-legallens-pk-change-in-production":
            logging.getLogger(__name__).warning(
                "Using default SECRET_KEY in production! Set SECRET_KEY in environment."
            )

    # Ensure required data directories exist
    for folder_key in ("UPLOAD_FOLDER", "INDEX_FOLDER", "RAW_DATA_FOLDER", "PROCESSED_DATA_FOLDER"):
        folder_path = app.config.get(folder_key)
        if folder_path:
            Path(folder_path).mkdir(parents=True, exist_ok=True)

    # Initialize Flask extensions
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    csrf.init_app(app)

    # Import models so Alembic / Flask-Migrate detects all 40 tables
    from app import models  # noqa: F401
    from app.models.authentication import User

    @login_manager.user_loader
    def load_user(user_id: str) -> User | None:
        try:
            return db.session.get(User, int(user_id))
        except (TypeError, ValueError):
            return None

    # Register all 8 Blueprints
    from app.blueprints.admin import admin_bp
    from app.blueprints.auth import auth_bp
    from app.blueprints.chatbot import chatbot_bp
    from app.blueprints.dashboard import dashboard_bp
    from app.blueprints.documents import documents_bp
    from app.blueprints.evaluation import evaluation_bp
    from app.blueprints.legal import legal_bp
    from app.blueprints.research import research_bp

    for bp in (
        dashboard_bp,
        auth_bp,
        legal_bp,
        chatbot_bp,
        research_bp,
        documents_bp,
        admin_bp,
        evaluation_bp,
    ):
        app.register_blueprint(bp)

    # Health check endpoint for PaaS load balancers (Render, Railway, Heroku)
    @app.get("/health")
    def health_check():
        return jsonify({"status": "ok"}), 200

    @app.get("/favicon.ico")
    def favicon():
        return "", 204

    # Error handlers (403, 404, 405, 500)
    @app.errorhandler(403)
    def forbidden_error(error):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found_error(error):
        return render_template("errors/404.html"), 404

    @app.errorhandler(405)
    def method_not_allowed_error(error):
        return render_template("errors/405.html"), 405

    @app.errorhandler(500)
    def internal_server_error(error):
        db.session.rollback()
        return render_template("errors/500.html"), 500

    # Global template context
    @app.context_processor
    def inject_globals():
        return {
            "app_name": "LegalLens PK",
            "legal_disclaimer": (
                "Legal Information Assistant — Not a substitute for a qualified advocate."
            ),
            "gemini_configured": bool(
                app.config.get("GEMINI_API_KEY")
                and not str(app.config.get("GEMINI_API_KEY")).startswith("your-")
            ),
        }

    # Configure safe logging (never log secrets)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    return app
