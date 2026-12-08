"""Clean Flask entry point for the Stock Intelligence Platform."""
from __future__ import annotations

from flask import Flask

from api.health import health_bp
from api.research import research_bp
from config.settings import settings


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["JSON_SORT_KEYS"] = False

    app.register_blueprint(health_bp)
    app.register_blueprint(research_bp)

    return app


app = create_app()


if __name__ == "__main__":
    app.run(
        host=settings.host,
        port=settings.port,
        debug=settings.debug,
    )
