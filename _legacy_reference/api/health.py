from flask import Blueprint, jsonify

from config.settings import settings

health_bp = Blueprint("health", __name__)


@health_bp.get("/api/health")
def health():
    return jsonify({
        "status": "ok",
        "service": settings.app_name,
        "version": settings.version,
    })
