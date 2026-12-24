"""Alpha Sentinel - optional Gemini narrative layer.

Design: the deterministic engine makes the decision (scores, verdict,
governance gate). Gemini, when a key is configured, only writes a short
analyst-style explanation of that decision. Its text is then checked by
``verify_grounding`` against named evidence fields; any unverified figure is
listed and the narrative is flagged.

Config (.env): GEMINI_API_KEY, optional GEMINI_MODEL (default
gemini-2.5-flash). The old gemini-1.5-flash model was retired by Google in
September 2025, which is why earlier versions silently fell back to rules.
"""
from __future__ import annotations

import json
import logging
import os
from typing import Any, Dict, Optional

import requests

from scoring import evaluate_deterministic, verify_grounding

logger = logging.getLogger("alpha_sentinel.llm")

DEFAULT_MODEL = "gemini-2.5-flash"
_last_error: Optional[str] = None

PROMPT = """You are a sell-side equity analyst covering Indian listed companies.
A rule-based engine has already scored the stock below and issued a verdict.
Write a concise explanation of that verdict for a portfolio manager.

Rules:
- Do NOT change or second-guess the verdict; explain it.
- 3 short paragraphs, max 120 words total: (1) what drives the call,
  (2) the main risk, (3) what would change the call.
- Only use numbers that appear in the DATA block, copied exactly. If a
  number is not there, describe it in words instead.
- Plain text. No headings, no bullet points, no markdown.

DATA:
{data}
"""


def _compact(bundle: Dict[str, Any], analysis: Dict[str, Any]) -> Dict[str, Any]:
    v = analysis["verdict"]
    return {
        "company": bundle.get("name"), "symbol": bundle.get("symbol"), "sector": bundle.get("sector"),
        "verdict": v["verdict"], "confidence": v["confidence"], "bull_score": v["bull_score"],
        "bear_score": v["bear_score"], "net": v["net"], "governance_gate": v["gate"],
        "price": bundle.get("price", {}).get("live"), "range_52w": bundle.get("range_52w"),
        "valuation": {k: bundle.get("valuation", {}).get(k) for k in ("pe", "pb", "ev_ebitda")},
        "ratios": bundle.get("ratios"), "analyst": {k: bundle.get("analyst", {}).get(k) for k in ("target_mean", "upside_pct", "buy_pct")},
        "technicals": {k: bundle.get("technicals", {}).get(k) for k in ("trend", "rsi14", "rvol", "ret_3m", "ret_1y")},
        "governance": {k: bundle.get("governance", {}).get(k) for k in ("promoter_pct", "pledge_pct", "promoter_change_yoy")},
        "top_bull_reasons": analysis["scores"]["bull"]["reasons"][:3],
        "top_bear_reasons": analysis["scores"]["bear"]["reasons"][:3],
    }


def llm_status() -> Dict[str, Any]:
    key = os.getenv("GEMINI_API_KEY", "").strip()
    return {"configured": bool(key), "model": os.getenv("GEMINI_MODEL", DEFAULT_MODEL) if key else None,
            "last_error": _last_error}


def _narrate(bundle: Dict[str, Any], analysis: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    global _last_error
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key:
        return None
    model = os.getenv("GEMINI_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    payload = {
        "contents": [{"parts": [{"text": PROMPT.format(data=json.dumps(_compact(bundle, analysis), default=str))}]}],
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 400},
    }
    try:
        r = requests.post(url, json=payload, timeout=20, headers={"x-goog-api-key": key})
        if r.status_code != 200:
            _last_error = f"HTTP {r.status_code} from {model}"
            logger.warning("Gemini narrative failed: %s", _last_error)
            return None
        parts = r.json().get("candidates", [{}])[0].get("content", {}).get("parts", [])
        text = " ".join(p.get("text", "") for p in parts).strip()
        if not text:
            _last_error = "empty response"
            return None
        _last_error = None
        ok, bad = verify_grounding(bundle, text, analysis)
        return {"text": text, "model": model, "grounded": ok, "unverified_figures": bad}
    except (requests.RequestException, ValueError, KeyError, IndexError) as e:
        _last_error = str(e)[:200]
        logger.warning("Gemini narrative error: %s", e)
        return None


def evaluate_stock(bundle: Dict[str, Any], prefer_llm: bool = True) -> Dict[str, Any]:
    analysis = evaluate_deterministic(bundle)
    if prefer_llm:
        narrative = _narrate(bundle, analysis)
        if narrative:
            analysis["narrative"] = narrative
            analysis["verdict"]["engine"] = f"rules + {narrative['model']} narrative"
    return analysis
