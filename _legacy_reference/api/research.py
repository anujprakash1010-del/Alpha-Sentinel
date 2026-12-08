from flask import Blueprint, jsonify, request

from config.symbols import normalize_symbol
from core.validators import validate_research_request

research_bp = Blueprint("research", __name__)


@research_bp.post("/api/research/validate")
def validate():
    """Phase 1 contract check; real research is intentionally added later."""
    try:
        payload = validate_research_request(request.get_json(silent=True) or {})
        return jsonify({
            "status": "ready",
            "symbol": payload.symbol,
            "ticker": normalize_symbol(payload.symbol),
            "phase": "phase1-foundation",
        })
    except ValueError as exc:
        return jsonify({"status": "error", "error": str(exc)}), 400
