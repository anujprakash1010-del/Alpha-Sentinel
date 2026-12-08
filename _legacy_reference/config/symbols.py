"""Centralized Yahoo Finance symbol normalization."""
from __future__ import annotations

SPECIAL_YAHOO_SYMBOLS = {
    "^NSEI",
    "USDINR=X",
    "CL=F",
    "GC=F",
}


def normalize_symbol(symbol: str) -> str:
    """Return the Yahoo-compatible ticker for an Indian equity or special asset."""
    clean = str(symbol).strip().upper()
    if not clean:
        raise ValueError("Stock symbol cannot be empty.")

    if clean in SPECIAL_YAHOO_SYMBOLS:
        return clean

    if clean.endswith(".NS"):
        return clean

    if clean.endswith(".BO"):
        return clean

    if clean.startswith("^") or "=" in clean:
        return clean

    return f"{clean}.NS"
