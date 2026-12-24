"""Alpha Sentinel - top-down market, macro and sector context.

Pulled live (Yahoo Finance daily bars, cached 30 min):
  * NIFTY 50 trend -> market regime (O'Neil's "M": confirmed uptrend,
    uptrend under pressure, correction),
  * India VIX, USD/INR and Brent crude 3-month moves,
  * NSE sectoral indices ranked by 3- and 6-month return relative to NIFTY
    (the "industry group rank" idea from IBD and sector rotation practice).

Policy rate facts change only at RBI meetings, so they are kept here with the
date and source and should be edited after each MPC meeting.
"""
from __future__ import annotations

import logging
import statistics
from typing import Any, Dict, List, Optional

import market_data as md

logger = logging.getLogger("alpha_sentinel.macro")

# Edit after each RBI Monetary Policy Committee meeting.
POLICY = {
    "repo_rate": 6.00,
    "previous_repo_rate": 5.50,
    "stance": "calibrated tightening",
    "direction": "rising",          # rising / falling / steady
    "decided": "4 Dec 2026",
    "next_meeting": "3-5 Feb 2027",
    "source": "RBI Monetary Policy Statement, 4 Dec 2026",
    "source_url": "https://www.rbi.org.in/Scripts/BS_PressReleaseDisplay.aspx?prid=64116",
}

# Assumptions behind the cost of equity used in the fair-value model.
RISK_FREE = 6.9        # % - long Indian government bond yield, assumption
EQUITY_RISK_PREMIUM = 6.0  # % - India ERP, assumption

SECTOR_INDICES = [
    # key, display name, Yahoo symbols to try in order
    ("it", "NIFTY IT", ["^CNXIT"]),
    ("bank", "NIFTY Bank", ["^NSEBANK"]),
    ("psubank", "NIFTY PSU Bank", ["^CNXPSUBANK"]),
    ("finserv", "NIFTY Financial Services", ["NIFTY_FIN_SERVICE.NS", "^CNXFIN"]),
    ("auto", "NIFTY Auto", ["^CNXAUTO"]),
    ("fmcg", "NIFTY FMCG", ["^CNXFMCG"]),
    ("pharma", "NIFTY Pharma", ["^CNXPHARMA"]),
    ("metal", "NIFTY Metal", ["^CNXMETAL"]),
    ("energy", "NIFTY Energy", ["^CNXENERGY"]),
    ("realty", "NIFTY Realty", ["^CNXREALTY"]),
    ("infra", "NIFTY Infrastructure", ["^CNXINFRA"]),
    ("media", "NIFTY Media", ["^CNXMEDIA"]),
    ("commodities", "NIFTY Commodities", ["^CNXCMDT"]),
    ("durables", "NIFTY Consumer Durables", ["NIFTY_CONSR_DURBL.NS"]),
    ("psu", "NIFTY PSE", ["^CNXPSE"]),
]

# How each sector tends to react to the macro factors below
# (+1 helps, -1 hurts, 0 little direct effect). Shown to the user verbatim.
SENSITIVITY = {
    "it":          {"rates": 0,  "inr_weak": +1, "crude_up": 0},
    "pharma":      {"rates": 0,  "inr_weak": +1, "crude_up": 0},
    "bank":        {"rates": 0,  "inr_weak": 0,  "crude_up": 0},
    "psubank":     {"rates": 0,  "inr_weak": 0,  "crude_up": 0},
    "finserv":     {"rates": -1, "inr_weak": 0,  "crude_up": 0},
    "auto":        {"rates": -1, "inr_weak": 0,  "crude_up": -1},
    "fmcg":        {"rates": 0,  "inr_weak": 0,  "crude_up": -1},
    "metal":       {"rates": 0,  "inr_weak": +1, "crude_up": 0},
    "energy":      {"rates": 0,  "inr_weak": 0,  "crude_up": 0},
    "realty":      {"rates": -1, "inr_weak": 0,  "crude_up": 0},
    "infra":       {"rates": -1, "inr_weak": 0,  "crude_up": 0},
    "media":       {"rates": 0,  "inr_weak": 0,  "crude_up": 0},
    "commodities": {"rates": 0,  "inr_weak": 0,  "crude_up": -1},
    "durables":    {"rates": -1, "inr_weak": -1, "crude_up": -1},
    "psu":         {"rates": 0,  "inr_weak": 0,  "crude_up": 0},
    "airlines":    {"rates": 0,  "inr_weak": -1, "crude_up": -1},
}

FACTOR_TEXT = {
    "rates": "RBI is raising rates: borrowing-heavy and rate-sensitive businesses face higher costs",
    "rates_down": "RBI is cutting rates: cheaper credit helps rate-sensitive businesses",
    "inr_weak": "Rupee weakened: exporters earn more, importers pay more",
    "inr_strong": "Rupee strengthened: exporters earn less, importers pay less",
    "crude_up": "Crude oil is up sharply: fuel and petrochemical costs rise",
    "crude_down": "Crude oil fell sharply: fuel and petrochemical costs ease",
}


def sector_key(sector: Optional[str], industry: Optional[str]) -> Optional[str]:
    s, i = (sector or "").lower(), (industry or "").lower()
    if "airline" in i:
        return "airlines"
    if s == "technology" or "information technology" in i or "software" in i:
        return "it"
    if "bank" in i:
        return "bank"
    if s == "financial services" or "insurance" in i or "credit" in i or "capital markets" in i:
        return "finserv"
    if "auto" in i or "vehicle" in i:
        return "auto"
    if s == "real estate" or "real estate" in i or "residential construction" in i:
        return "realty"
    if s == "consumer defensive" or "household" in i or "packaged foods" in i or "tobacco" in i or "beverages" in i:
        return "fmcg"
    if s == "healthcare" or "drug" in i or "pharma" in i:
        return "pharma"
    if "steel" in i or "aluminum" in i or "copper" in i or "metal" in i or "mining" in i:
        return "metal"
    if "chemical" in i or "paint" in i or "agricultural inputs" in i or "paper" in i:
        return "commodities"
    if s in ("energy", "utilities") or "oil" in i or "gas" in i or "power" in i or "utilities" in i:
        return "energy"
    if s == "communication services" and ("entertainment" in i or "broadcast" in i or "publishing" in i):
        return "media"
    if s == "communication services" or "telecom" in i:
        return "infra"
    if s == "industrials" or "building materials" in i or "construction" in i or "engineering" in i:
        return "infra"
    if s == "consumer cyclical":
        return "durables"
    if s == "basic materials":
        return "commodities"
    return None


def _series_stats(bars: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    closes = [b["close"] for b in bars if b.get("close")]
    if len(closes) < 60:
        return None
    last = closes[-1]

    def ret(n):
        return round((last / closes[-1 - n] - 1) * 100, 2) if len(closes) > n else None

    sma50 = statistics.mean(closes[-50:])
    sma200 = statistics.mean(closes[-200:]) if len(closes) >= 200 else None
    return {"last": round(last, 2), "ret_1m": ret(21), "ret_3m": ret(63), "ret_6m": ret(126), "ret_1y": ret(250),
            "sma50": round(sma50, 2), "sma200": round(sma200, 2) if sma200 else None,
            "above_50": last > sma50, "above_200": (last > sma200) if sma200 else None,
            "sma50_rising": statistics.mean(closes[-50:]) > statistics.mean(closes[-60:-10])}


def _first_history(symbols: List[str]) -> Optional[List[Dict[str, Any]]]:
    for s in symbols:
        try:
            bars = md.get_history(s, "2y")
            if bars and len(bars) >= 60:
                return bars
        except Exception as e:  # noqa: BLE001 - try the next alias
            logger.debug("history %s failed: %s", s, e)
    return None


def _regime(n: Dict[str, Any]) -> Dict[str, Any]:
    if n.get("above_50") and n.get("above_200") and n.get("sma50_rising"):
        state, label, tilt = "uptrend", "Confirmed uptrend", 1
        note = "NIFTY is above its rising 50-day and 200-day averages"
    elif n.get("above_200"):
        state, label, tilt = "pressure", "Uptrend under pressure", 0
        note = "NIFTY is above its 200-day average but has lost short-term momentum"
    elif n.get("above_200") is False:
        state, label, tilt = "correction", "Market in correction", -1
        note = "NIFTY is below its 200-day average"
    else:
        state, label, tilt = "unknown", "Not enough history", 0
        note = "not enough NIFTY history"
    return {"state": state, "label": label, "tilt": tilt, "note": note}


def snapshot() -> Dict[str, Any]:
    def _f():
        jobs = {"nifty": lambda: md.get_history("^NSEI", "2y"),
                "vix": lambda: md.get_history("^INDIAVIX", "1y"),
                "usdinr": lambda: md.get_history("INR=X", "1y"),
                "brent": lambda: md.get_history("BZ=F", "1y")}
        for key, name, syms in SECTOR_INDICES:
            jobs[f"sec:{key}"] = (lambda syms=syms: _first_history(syms))
        res = md.parallel(jobs, timeout=40)
        nifty = _series_stats(res.get("nifty") or [])
        if not nifty:
            return {}
        out: Dict[str, Any] = {"nifty": nifty, "regime": _regime(nifty), "policy": POLICY,
                               "assumptions": {"risk_free": RISK_FREE, "equity_risk_premium": EQUITY_RISK_PREMIUM}}
        vix = _series_stats(res.get("vix") or [])
        if vix:
            out["vix"] = {"last": vix["last"], "ret_1m": vix["ret_1m"],
                          "state": "high" if vix["last"] >= 20 else "elevated" if vix["last"] >= 16 else "calm"}
        fx = _series_stats(res.get("usdinr") or [])
        if fx:
            out["usdinr"] = {"last": fx["last"], "ret_3m": fx["ret_3m"]}
        oil = _series_stats(res.get("brent") or [])
        if oil:
            out["brent"] = {"last": oil["last"], "ret_3m": oil["ret_3m"]}
        sectors = []
        for key, name, _ in SECTOR_INDICES:
            st = _series_stats(res.get(f"sec:{key}") or [])
            if not st or st["ret_3m"] is None or nifty["ret_3m"] is None:
                continue
            rel3 = st["ret_3m"] - nifty["ret_3m"]
            rel6 = (st["ret_6m"] - nifty["ret_6m"]) if st["ret_6m"] is not None and nifty["ret_6m"] is not None else rel3
            sectors.append({"key": key, "name": name, "ret_1m": st["ret_1m"], "ret_3m": st["ret_3m"], "ret_6m": st["ret_6m"],
                            "rel_3m": round(rel3, 2), "rel_6m": round(rel6, 2), "above_200": st["above_200"],
                            "rs": round(0.6 * rel3 + 0.4 * rel6, 2)})
        sectors.sort(key=lambda s: -s["rs"])
        for i, s in enumerate(sectors):
            s["rank"] = i + 1
        out["sectors"] = sectors
        out["factors"] = active_factors(out)
        out["as_of"] = md.now_ist().isoformat(timespec="minutes")
        return out
    return md.cached("macro_v1", "macro", _f, persist=True) or {}


def active_factors(snap: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Which macro factors are 'on' right now, with the evidence."""
    f = []
    d = POLICY.get("direction")
    if d == "rising":
        f.append({"key": "rates", "sign": 1, "evidence": f"repo {POLICY['previous_repo_rate']:.2f}% → {POLICY['repo_rate']:.2f}% ({POLICY['decided']})"})
    elif d == "falling":
        f.append({"key": "rates", "sign": -1, "evidence": f"repo {POLICY['previous_repo_rate']:.2f}% → {POLICY['repo_rate']:.2f}% ({POLICY['decided']})"})
    fx = (snap.get("usdinr") or {}).get("ret_3m")
    if fx is not None and abs(fx) >= 1.5:
        f.append({"key": "inr_weak", "sign": 1 if fx > 0 else -1, "evidence": f"USD/INR {fx:+.1f}% in 3 months"})
    oil = (snap.get("brent") or {}).get("ret_3m")
    if oil is not None and abs(oil) >= 8:
        f.append({"key": "crude_up", "sign": 1 if oil > 0 else -1, "evidence": f"Brent {oil:+.1f}% in 3 months"})
    return f


def for_company(sector: Optional[str], industry: Optional[str], snap: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Market regime, the company's sector standing and how today's macro factors hit it."""
    snap = snap if snap is not None else snapshot()
    key = sector_key(sector, industry)
    out: Dict[str, Any] = {"available": bool(snap), "sector_key": key}
    if not snap:
        return out
    out.update({"regime": snap.get("regime"), "nifty": snap.get("nifty"), "vix": snap.get("vix"),
                "usdinr": snap.get("usdinr"), "brent": snap.get("brent"), "policy": snap.get("policy"),
                "assumptions": snap.get("assumptions"), "as_of": snap.get("as_of")})
    sectors = snap.get("sectors") or []
    idx_key = "energy" if key == "airlines" else key
    me = next((s for s in sectors if s["key"] == idx_key), None)
    if me:
        out["sector"] = {**me, "of": len(sectors)}
    sens = SENSITIVITY.get(key or "", {})
    impacts = []
    for fac in snap.get("factors") or []:
        k, sign = fac["key"], fac["sign"]
        s = sens.get(k, 0)
        effect = s * sign
        text_key = k if sign > 0 else {"rates": "rates_down", "inr_weak": "inr_strong", "crude_up": "crude_down"}[k]
        impacts.append({"factor": k, "text": FACTOR_TEXT[text_key], "evidence": fac["evidence"],
                        "effect": effect, "sensitivity": s})
    out["impacts"] = impacts
    out["sensitivity"] = sens
    return out
