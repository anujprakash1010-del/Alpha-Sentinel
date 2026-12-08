"""Input validation shared by API and research layers."""
from __future__ import annotations

from .schemas import ResearchRequest


def validate_research_request(payload: dict) -> ResearchRequest:
    if not isinstance(payload, dict):
        raise ValueError("Request body must be a JSON object.")

    symbol = payload.get("symbol")
    if not isinstance(symbol, str) or not symbol.strip():
        raise ValueError("Field 'symbol' is required and must be a non-empty string.")

    return ResearchRequest(symbol=symbol.strip().upper())
