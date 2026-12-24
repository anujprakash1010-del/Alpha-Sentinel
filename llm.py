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

import methodology
from scoring import verify_grounding

logger = logging.getLogger("alpha_sentinel.llm")

DEFAULT_MODEL = "gemini-2.5-flash"
_last_error: Optional[str] = None

PROMPT = """You are a sell-side equity analyst covering Indian listed companies.
A rule-based engine has already scored the stock below and issued a verdict.
Write a concise explanation of that verdict for a portfolio manager.

Rules:
- Do NOT change or second-guess the verdict; explain it.
- 3 short paragraphs, max 110 words total: (1) what drives the call,
  (2) the main risk, (3) what would change the call.
- Plain, specific language. No hype words.
- Only use numbers that appear in the DATA block, copied exactly. If a
  number is not there, describe it in words instead.
- Plain text. No headings, no bullet points, no markdown.

DATA:
{data}
"""


def _compact(bundle: Dict[str, Any], analysis: Dict[str, Any]) -> Dict[str, Any]:
    d = analysis["decision"]
    fv = analysis.get("fair_value") or {}
    return {
        "company": bundle.get("name"), "symbol": bundle.get("symbol"), "sector": bundle.get("sector"),
        "verdict": d["verdict"], "conviction": d["conviction"], "scores": d["scores"],
        "style": d["style"]["label"], "red_flags": [f["text"] for f in d["red_flags"]],
        "pillars": {k: p["score"] for k, p in analysis["pillars"].items()},
        "fair_value": {k: fv.get(k) for k in ("value", "buy_below", "uncertainty", "band")},
        "price": bundle.get("price", {}).get("live"),
        "valuation": {k: bundle.get("valuation", {}).get(k) for k in ("pe", "pb", "ev_ebitda")},
        "ratios": {k: bundle.get("ratios", {}).get(k) for k in ("roe", "roce", "revenue_growth", "eps_growth", "debt_to_equity")},
        "market": (bundle.get("macro") or {}).get("regime", {}).get("label"),
        "what_would_change": d["what_would_change"],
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
    analysis = methodology.evaluate(bundle)
    if prefer_llm:
        narrative = _narrate(bundle, analysis)
        if narrative:
            analysis["narrative"] = narrative
            analysis["verdict"]["engine"] = f"{methodology.ENGINE} + {narrative['model']} narrative"
    return analysis
