"""Alpha Sentinel LLM Debate Engine with Gemini Integration and Grounding Verification."""
from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, Optional
import requests

from scoring import evaluate_deterministic, verify_grounding

ALPHA_SENTINEL_PROMPT = """You are Alpha Sentinel, an institutional quant research workstation panel analyzing Indian equities (NSE/BSE).

Debate the provided stock evidence bundle (including SEBI BRSR ESG disclosures and qualitative management track record) and return a single valid JSON object formatted EXACTLY as:
{
  "scores": {
    "scout": {
      "score": <0-100 integer>,
      "reasons": ["<dense momentum / volume observation, max 20 words>"]
    },
    "technician": {
      "score": <0-100 integer>,
      "reasons": ["<moving average / RSI / trend observation, max 20 words>"]
    },
    "fundamentalist": {
      "score": <0-100 integer>,
      "reasons": ["<valuation / margin / capital allocation point, max 20 words>"]
    },
    "newsdesk": {
      "score": <0-100 integer>,
      "reasons": ["<headline catalyst / sentiment summary, max 20 words>"]
    },
    "esg_guardian": {
      "score": <0-100 integer>,
      "reasons": ["<SEBI BRSR / promoter pledge / management integrity observation, max 20 words>"]
    },
    "bull": {
      "score": <0-100 conviction>,
      "reasons": ["<primary thesis to buy, max 25 words>"]
    },
    "bear": {
      "score": <0-100 conviction>,
      "reasons": ["<primary downside risk / vulnerability / governance flag, max 25 words>"]
    }
  },
  "verdict": {
    "winner": "Bull" | "Bear",
    "verdict": "BUY" | "WATCH" | "AVOID",
    "confidence": <1-10 integer>,
    "rationale": "<institutional judge summary, max 2 concise sentences>",
    "key_catalyst": "<top fundamental/technical/governance catalyst>",
    "bull_score": <same as bull score>,
    "bear_score": <same as bear score>,
    "net": <bull_score - bear_score>
  }
}

RULES:
1. BUY requires favorable risk/reward with confirmed volume / momentum leadership AND clean governance. Confidence 7-10.
2. WATCH if constructive but consolidating or awaiting confirmation. Confidence 4-6.
3. AVOID if negative trend, heavy drawdown, severe governance/promoter risks, or negative news drag. Confidence 6-9.
4. GOVERNANCE GATING: If promoter pledging is high (>10%) or governance is compromised, cap the verdict to WATCH or AVOID.
5. STRICT GROUNDING: Every number cited MUST exist in the evidence. If missing, say 'data unavailable'.
6. Return ONLY the raw JSON object."""


def _call_gemini_api(api_key: str, evidence: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={api_key}"
    prompt = (
        f"{ALPHA_SENTINEL_PROMPT}\n\n"
        f"STOCK EVIDENCE BUNDLE:\n"
        f"{json.dumps(evidence, indent=2)}\n\n"
        f"Analyze this security and return the JSON debate output."
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"}
    }
    try:
        resp = requests.post(url, json=payload, timeout=20)
        if resp.status_code != 200:
            return None
        data = resp.json()
        candidates = data.get("candidates", [])
        if not candidates:
            return None
        text = candidates[0].get("content", {}).get("parts", [{}])[0].get("text", "")
        cleaned = re.sub(r"^```json\s*", "", text.strip())
        cleaned = re.sub(r"\s*```$", "", cleaned)
        parsed = json.loads(cleaned)
        if "scores" in parsed and "verdict" in parsed:
            parsed["verdict"]["engine"] = "gemini"
            return parsed
    except Exception:
        return None
    return None


def evaluate_stock(evidence: Dict[str, Any], prefer_llm: bool = True) -> Dict[str, Any]:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if prefer_llm and api_key:
        llm_result = _call_gemini_api(api_key, evidence)
        if llm_result:
            text_to_check = f"{llm_result.get('verdict', {}).get('rationale', '')} {llm_result.get('verdict', {}).get('key_catalyst', '')}"
            is_grounded, ungrounded = verify_grounding(evidence, text_to_check)
            if not is_grounded:
                llm_result["verdict"]["grounding_warning"] = f"Unverified figures cited: {', '.join(ungrounded)}"
            return llm_result

    return evaluate_deterministic(evidence)
