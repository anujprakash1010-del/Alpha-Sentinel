from flask import Blueprint, jsonify, request
from config.symbols import normalize_symbol
from core.validators import validate_research_request

research_bp = Blueprint("research", __name__)

@research_bp.post("/api/research/validate")
def validate():
    try:
        req = validate_research_request(request.get_json(silent=True) or {})
        return jsonify({"status":"ready","symbol":req.symbol,"ticker":normalize_symbol(req.symbol),"phase":"foundation"})
    except ValueError as exc:
        return jsonify({"status":"error","error":str(exc)}), 400
