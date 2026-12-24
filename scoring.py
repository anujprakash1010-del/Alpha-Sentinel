"""Alpha Sentinel - deterministic multi-agent scoring.

Eight agents read the evidence bundle. Each agent:
  * starts from a base score,
  * applies transparent rules worth fixed points,
  * SKIPS any rule whose input is missing (and records it as untested),
  * returns its score, the human-readable reasons and a list of factors
    (label, points, value) so the UI can show exactly how it was built.

The Judge combines them:
  composite  = weighted blend of the five specialist agents (shown, and used
               to break ties / set confidence),
  net        = Bull - Bear (the decision driver),
  leadership = top 40% of the 52-week range, or completed-session RVOL >= 2.0,
  governance gate (blocks BUY): promoter pledge > 15 %, curated governance
               pillar < 45, ESG Guardian < 40, or promoter holding cut by more
               than 5 points in a year.

Weights are hand-set and documented here; calibrate them against the audit
log before treating confidence as a probability.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Set, Tuple


def g(d: Any, *keys, default=None):
    cur = d
    for k in keys:
        if not isinstance(cur, dict):
            return default
        cur = cur.get(k)
        if cur is None:
            return default
    return cur


# Plain-English statement of every rule, shown in the UI drill-down so a reader
# can see the exact thresholds behind each point.
RULEBOOK: Dict[str, Dict[str, str]] = {
    "scout": {
        "RVOL": "≥ 2.5x average volume: +18 · ≥ 1.4x: +8 · < 0.7x: −6",
        "52-week position": "≥ 85% of the 52-week range: +15 · < 25%: −15",
        "3-month return": "≥ +15%: +10 · ≤ −15%: −10",
        "Day change": "> +2% today: +6 · < −2% today: −6",
    },
    "technician": {
        "Trend": "price > SMA20 > SMA50 (uptrend): +15 · price < SMA20 < SMA50 (downtrend): −18",
        "200-day average": "above the 200-day average: +8 · below: −8",
        "RSI(14)": "55–70: +10 · above 75: −6 · below 35: −10",
        "Close in day range": "closed in the top 20% of the day's range: +5",
    },
    "fundamentalist": {
        "ROE": "≥ 18%: +12 · < 8%: −10",
        "ROCE": "≥ 18%: +8 · < 8%: −6",
        "Revenue growth": "≥ 12% YoY: +8 · below 0%: −8",
        "EPS growth": "≥ 15% YoY: +8 · below 0%: −8",
        "Debt / equity": "> 1.5 (non-financials): −8 · < 0.3: +4",
        "Cash conversion": "CFO / PAT ≥ 0.9: +5 · < 0.5 (non-financials): −6",
        "P/E vs peers": "≥ 20% cheaper than the peer median: +6 · ≥ 40% dearer: −6",
        "Analyst upside": "mean target ≥ 12% above price: +8 · below price: −8",
    },
    "newsdesk": {
        "Headline tone": "+6 per net positive headline (max +20) · −8 per net negative (max −24)",
    },
    "esg_guardian": {
        "ESG risk (Sustainalytics)": "risk < 20: +12 · 30–40: −4 · ≥ 40: −12",
        "Controversy level": "level 4 or 5 of 5: −10",
        "Promoter pledge": "0%: +8 · up to 10%: −6 · above 10%: −16",
        "Promoter holding change (1y)": "raised ≥ 1 pt: +4 · cut ≥ 5 pts: −10",
        "Board independence": "≥ 60% independent directors: +6",
        "Management quality": "curated score ≥ 88: +8 · below 60: −12",
        "Red flags": "any curated governance red flag: −8",
    },
    "bull": {
        "RVOL": "≥ 2.5x: +16 · ≥ 1.4x: +7",
        "Trend": "confirmed uptrend: +14",
        "52-week position": "≥ 80% of the 52-week range: +12",
        "Analyst upside": "≥ 10% upside to the mean target: +10",
        "EPS growth": "≥ 15%: +10",
        "ROE": "≥ 18%: +6",
        "ESG / management": "ESG Guardian ≥ 70: +6",
        "News": "more positive than negative headlines: +6",
    },
    "bear": {
        "Trend": "confirmed downtrend: +18",
        "RVOL": "< 0.7x average volume: +6",
        "Drawdown from high": "≥ 20% below the 52-week high: +12",
        "52-week position": "< 25% of the 52-week range: +10",
        "Analyst upside": "≤ 2% upside left: +10",
        "P/E vs peers": "≥ 50% above the peer median: +8",
        "EPS growth": "falling more than 5%: +10",
        "Debt / equity": "> 2 (non-financials): +8",
        "Promoter pledge": "> 10% pledged: +15",
        "Promoter selling": "promoters sold ≥ 3 pts in a year: +8",
        "Red flags": "any curated governance red flag: +6",
        "News": "more negative than positive headlines: +10",
    },
}

AGENT_ROLE = {
    "scout": "Looks for unusual activity: volume spikes, 52-week extremes and sharp moves.",
    "technician": "Reads the trend: moving averages, RSI momentum and where the day closed.",
    "fundamentalist": "Judges the business: returns on capital, growth, leverage, cash quality and valuation vs peers.",
    "newsdesk": "Scores the tone of the latest headlines with a transparent keyword lexicon.",
    "esg_guardian": "Checks governance and sustainability: ESG risk, pledging, promoter behaviour and management.",
    "bull": "Builds the strongest case FOR owning the stock from the same evidence.",
    "bear": "Builds the strongest case AGAINST owning the stock from the same evidence.",
    "judge": "Weighs Bull vs Bear, checks price leadership and the governance gate, then issues the verdict.",
}


class Agent:
    def __init__(self, name: str, base: float, lo: int = 5, hi: int = 95):
        self.name, self.base, self.score, self.lo, self.hi = name, base, base, lo, hi
        self.factors: List[Dict[str, Any]] = []
        self.checks: List[Dict[str, Any]] = []
        self.tested = 0
        self.untested: List[str] = []

    def rule(self, label: str, value: Any, points_fn) -> None:
        """points_fn(value) -> (points, reason) or (0, None). Skipped if value is None."""
        desc = RULEBOOK.get(self.name, {}).get(label, "")
        if value is None:
            self.untested.append(label)
            self.checks.append({"input": label, "value": None, "points": 0, "result": "not tested: data unavailable",
                                "rule": desc, "status": "untested"})
            return
        self.tested += 1
        pts, reason = points_fn(value)
        shown = value if isinstance(value, (int, float, str)) else (value[0] if isinstance(value, list) and value else str(value))
        if isinstance(shown, float):
            shown = round(shown, 2)
        self.checks.append({"input": label, "value": shown, "points": pts,
                            "result": reason or "inside the neutral band: no points", "rule": desc,
                            "status": "fired" if pts else "neutral"})
        if pts:
            self.score += pts
            self.factors.append({"label": reason, "points": pts, "input": label, "value": shown})

    def result(self, default_reason: str) -> Dict[str, Any]:
        total = self.tested + len(self.untested)
        reasons = [f["label"] for f in sorted(self.factors, key=lambda f: -abs(f["points"]))]
        if not reasons:
            reasons = [default_reason]
        raw = round(self.score)
        final = int(max(self.lo, min(self.hi, raw)))
        return {
            "score": final,
            "base": self.base,
            "raw": raw,
            "clamped": raw != final,
            "bounds": [self.lo, self.hi],
            "reasons": reasons,
            "factors": self.factors,
            "checks": self.checks,
            "role": AGENT_ROLE.get(self.name, ""),
            "coverage": round(self.tested / total, 2) if total else 0.0,
            "untested": self.untested,
        }


def _fmt(v, suffix=""):
    return f"{v:,.1f}{suffix}" if isinstance(v, (int, float)) else str(v)


# ---------------------------------------------------------------------------
def score_scout(e: Dict[str, Any]) -> Dict[str, Any]:
    a = Agent("scout", 50)
    a.rule("RVOL", g(e, "technicals", "rvol"), lambda v:
           (18, f"Heavy volume: {v:.1f}x the 20-day average") if v >= 2.5 else
           (8, f"Above-average volume ({v:.1f}x)") if v >= 1.4 else
           (-6, f"Thin volume ({v:.1f}x)") if v < 0.7 else (0, None))
    a.rule("52-week position", g(e, "range_52w", "position_pct"), lambda v:
           (15, f"Trading near the 52-week high ({v:.0f}% of range)") if v >= 85 else
           (-15, f"Near the 52-week low ({v:.0f}% of range)") if v < 25 else (0, None))
    a.rule("3-month return", g(e, "technicals", "ret_3m"), lambda v:
           (10, f"Strong 3-month momentum ({v:+.1f}%)") if v >= 15 else
           (-10, f"Weak 3-month momentum ({v:+.1f}%)") if v <= -15 else (0, None))
    a.rule("Day change", g(e, "price", "day_change_pct"), lambda v:
           (6, f"Up {v:.1f}% today") if v > 2 else (-6, f"Down {abs(v):.1f}% today") if v < -2 else (0, None))
    return a.result("Momentum and volume are unremarkable")


def score_technician(e: Dict[str, Any]) -> Dict[str, Any]:
    a = Agent("technician", 50)
    t = e.get("technicals") or {}
    a.rule("Trend", t.get("trend"), lambda v:
           (15, f"Uptrend: price above SMA20 ({_fmt(t.get('price_vs_sma20'), '%')}) above SMA50") if v == "bullish" else
           (-18, "Downtrend: price below SMA20 below SMA50") if v == "bearish" else (0, None))
    a.rule("200-day average", t.get("price_vs_sma200"), lambda v:
           (8, f"Above the 200-day average ({v:+.1f}%)") if v > 0 else (-8, f"Below the 200-day average ({v:+.1f}%)"))
    a.rule("RSI(14)", t.get("rsi14"), lambda v:
           (10, f"RSI {v:.0f}: positive momentum zone (55-70)") if 55 <= v <= 70 else
           (-6, f"RSI {v:.0f}: overbought, pullback risk") if v > 75 else
           (-10, f"RSI {v:.0f}: weak momentum") if v < 35 else (0, None))
    a.rule("Close in day range", t.get("day_range_pos"), lambda v:
           (5, f"Closed near the day's high ({v:.0f}% of range)") if v >= 80 else (0, None))
    return a.result("Price is consolidating inside its moving averages")


def score_fundamentalist(e: Dict[str, Any]) -> Dict[str, Any]:
    a = Agent("fundamentalist", 50)
    r = e.get("ratios") or {}
    a.rule("ROE", r.get("roe"), lambda v:
           (12, f"High return on equity ({v:.1f}%)") if v >= 18 else
           (-10, f"Low return on equity ({v:.1f}%)") if v < 8 else (0, None))
    a.rule("ROCE", r.get("roce"), lambda v:
           (8, f"High return on capital employed ({v:.1f}%)") if v >= 18 else
           (-6, f"Low ROCE ({v:.1f}%)") if v < 8 else (0, None))
    a.rule("Revenue growth", r.get("revenue_growth"), lambda v:
           (8, f"Revenue growing {v:.1f}% YoY") if v >= 12 else (-8, f"Revenue shrinking ({v:.1f}% YoY)") if v < 0 else (0, None))
    a.rule("EPS growth", r.get("eps_growth"), lambda v:
           (8, f"EPS growing {v:.1f}% YoY") if v >= 15 else (-8, f"EPS falling ({v:.1f}% YoY)") if v < 0 else (0, None))
    a.rule("Debt / equity", r.get("debt_to_equity"), lambda v:
           (-8, f"High leverage (debt/equity {v:.2f})") if v > 1.5 and not e.get("is_financial") else
           (4, f"Low leverage (debt/equity {v:.2f})") if v < 0.3 else (0, None))
    a.rule("Cash conversion", r.get("cfo_to_pat"), lambda v:
           (5, f"Profits backed by cash (CFO/PAT {v:.2f})") if v >= 0.9 else
           (-6, f"Weak cash conversion (CFO/PAT {v:.2f})") if v < 0.5 and not e.get("is_financial") else (0, None))
    a.rule("P/E vs peers", g(e, "valuation_vs_peers", "pe_premium_pct"), lambda v:
           (6, f"P/E {abs(v):.0f}% below peer median") if v <= -20 else
           (-6, f"P/E {v:.0f}% above peer median") if v >= 40 else (0, None))
    a.rule("Analyst upside", g(e, "analyst", "upside_pct"), lambda v:
           (8, f"Analyst mean target {v:+.1f}% away") if v >= 12 else (-8, f"Price above analyst target ({v:+.1f}%)") if v < 0 else (0, None))
    return a.result("Fundamentals are in line")


def score_newsdesk(e: Dict[str, Any]) -> Dict[str, Any]:
    a = Agent("newsdesk", 50)
    n = e.get("news") or {}
    total = n.get("total") or 0
    net = (n.get("positive", 0) - n.get("negative", 0)) if total else None
    a.rule("Headline tone", net, lambda v:
           (min(20, v * 6), f"Net {v} positive headline(s) of {total}") if v > 0 else
           (-min(24, abs(v) * 8), f"Net {abs(v)} negative headline(s) of {total}") if v < 0 else (0, None))
    return a.result(f"Balanced news flow ({total} headlines)" if total else "No live headlines")


def score_esg_guardian(e: Dict[str, Any]) -> Dict[str, Any]:
    a = Agent("esg_guardian", 50, hi=98)
    esg = e.get("esg") or {}
    gov = e.get("governance") or {}
    mgmt = e.get("management") or {}
    a.rule("ESG risk (Sustainalytics)", esg.get("risk_score"), lambda v:
           (12, f"Low ESG risk ({v:.1f}, {esg.get('risk_band')})") if v < 20 else
           (-12, f"High ESG risk ({v:.1f}, {esg.get('risk_band')})") if v >= 40 else
           (-4, f"Medium-high ESG risk ({v:.1f})") if v >= 30 else (0, None))
    a.rule("Controversy level", esg.get("controversy_level"), lambda v:
           (-10, f"Serious controversy flagged (level {v:.0f}/5)") if v >= 4 else (0, None))
    a.rule("Promoter pledge", gov.get("pledge_pct"), lambda v:
           (8, "No promoter shares pledged") if v == 0 else
           (-16, f"Promoter pledge {v:.1f}% of holding") if v > 10 else (-6, f"Some promoter pledge ({v:.1f}%)"))
    a.rule("Promoter holding change (1y)", gov.get("promoter_change_yoy"), lambda v:
           (-10, f"Promoters cut holding by {abs(v):.1f} pts in a year") if v <= -5 else
           (4, f"Promoters raised holding by {v:.1f} pts") if v >= 1 else (0, None))
    gov_p = g(esg, "pillars", "governance") or {}
    a.rule("Board independence", gov_p.get("board_independence_pct"), lambda v:
           (6, f"Majority-independent board ({v:.0f}%)") if v >= 60 else (0, None))
    a.rule("Management quality", mgmt.get("mgmt_score"), lambda v:
           (8, f"Strong management track record ({v}/100, curated)") if v >= 88 else
           (-12, f"Management concerns ({v}/100, curated)") if v < 60 else (0, None))
    flags = g(mgmt, "qualitative", "governance_red_flags")
    a.rule("Red flags", flags if mgmt.get("available") else None, lambda v:
           (-8, f"Governance watchpoint: {v[0]}") if v else (0, None))
    return a.result("No governance signal in either direction")


def score_bull(e: Dict[str, Any]) -> Dict[str, Any]:
    a = Agent("bull", 30)
    t = e.get("technicals") or {}
    r = e.get("ratios") or {}
    a.rule("RVOL", t.get("rvol"), lambda v:
           (16, f"Accumulation: {v:.1f}x average volume") if v >= 2.5 else (7, f"Above-average volume ({v:.1f}x)") if v >= 1.4 else (0, None))
    a.rule("Trend", t.get("trend"), lambda v: (14, "Confirmed uptrend above key averages") if v == "bullish" else (0, None))
    a.rule("52-week position", g(e, "range_52w", "position_pct"), lambda v:
           (12, f"Leadership: {v:.0f}% of 52-week range") if v >= 80 else (0, None))
    a.rule("Analyst upside", g(e, "analyst", "upside_pct"), lambda v:
           (10, f"Analysts see {v:+.1f}% upside") if v >= 10 else (0, None))
    a.rule("EPS growth", r.get("eps_growth"), lambda v:
           (10, f"Earnings compounding ({v:+.1f}% EPS growth)") if v >= 15 else (0, None))
    a.rule("ROE", r.get("roe"), lambda v: (6, f"Quality business (ROE {v:.1f}%)") if v >= 18 else (0, None))
    a.rule("ESG / management", e.get("esg_guardian_score"), lambda v:
           (6, "Strong governance profile supports a premium") if v >= 70 else (0, None))
    net_news = (g(e, "news", "positive", default=0) - g(e, "news", "negative", default=0)) if g(e, "news", "total") else None
    a.rule("News", net_news, lambda v: (6, "Supportive news flow") if v > 0 else (0, None))
    return a.result("Few bullish catalysts right now")


def score_bear(e: Dict[str, Any]) -> Dict[str, Any]:
    a = Agent("bear", 25)
    t = e.get("technicals") or {}
    r = e.get("ratios") or {}
    gov = e.get("governance") or {}
    a.rule("Trend", t.get("trend"), lambda v: (18, "Downtrend: lower highs below key averages") if v == "bearish" else (0, None))
    a.rule("RVOL", t.get("rvol"), lambda v: (6, f"No volume conviction ({v:.1f}x)") if v < 0.7 else (0, None))
    a.rule("Drawdown from high", g(e, "range_52w", "pct_from_high"), lambda v:
           (12, f"{abs(v):.0f}% below the 52-week high") if v <= -20 else (0, None))
    a.rule("52-week position", g(e, "range_52w", "position_pct"), lambda v:
           (10, f"Stuck near the 52-week low ({v:.0f}% of range)") if v < 25 else (0, None))
    a.rule("Analyst upside", g(e, "analyst", "upside_pct"), lambda v:
           (10, f"Little analyst upside left ({v:+.1f}%)") if v <= 2 else (0, None))
    a.rule("P/E vs peers", g(e, "valuation_vs_peers", "pe_premium_pct"), lambda v:
           (8, f"Valuation stretched: P/E {v:.0f}% above peers") if v >= 50 else (0, None))
    a.rule("EPS growth", r.get("eps_growth"), lambda v: (10, f"Earnings falling ({v:+.1f}%)") if v < -5 else (0, None))
    a.rule("Debt / equity", r.get("debt_to_equity"), lambda v:
           (8, f"Balance-sheet risk: debt/equity {v:.2f}") if v > 2 and not e.get("is_financial") else (0, None))
    a.rule("Promoter pledge", gov.get("pledge_pct"), lambda v:
           (15, f"Promoter pledge {v:.1f}%: forced-selling risk") if v > 10 else (0, None))
    a.rule("Promoter selling", gov.get("promoter_change_yoy"), lambda v:
           (8, f"Promoters sold {abs(v):.1f} pts in a year") if v <= -3 else (0, None))
    flags = g(e, "management", "qualitative", "governance_red_flags")
    a.rule("Red flags", flags if g(e, "management", "available") else None, lambda v:
           (6, f"Watchpoint: {v[0]}") if v else (0, None))
    net_news = (g(e, "news", "negative", default=0) - g(e, "news", "positive", default=0)) if g(e, "news", "total") else None
    a.rule("News", net_news, lambda v: (10, f"Negative news flow (net {v})") if v > 0 else (0, None))
    return a.result("No major structural risk found")


# ---------------------------------------------------------------------------
COMPOSITE_WEIGHTS = {"scout": 0.15, "technician": 0.20, "fundamentalist": 0.35, "newsdesk": 0.10, "esg_guardian": 0.20}


def governance_gate(e: Dict[str, Any], esg_guardian_score: int) -> Dict[str, Any]:
    reasons, checks = [], []
    pledge = g(e, "governance", "pledge_pct")
    if pledge is not None:
        checks.append("promoter pledge")
        if pledge > 15:
            reasons.append(f"Promoter pledge {pledge:.1f}% (> 15%)")
    chg = g(e, "governance", "promoter_change_yoy")
    if chg is not None:
        checks.append("promoter holding trend")
        if chg <= -5:
            reasons.append(f"Promoter holding down {abs(chg):.1f} pts in a year")
    gov_pillar = g(e, "esg", "pillars", "governance", "score")
    if gov_pillar is not None:
        checks.append("governance pillar")
        if gov_pillar < 45:
            reasons.append(f"Governance pillar {gov_pillar}/100 (< 45)")
    risk = g(e, "esg", "risk_score")
    if risk is not None:
        checks.append("ESG risk")
    if esg_guardian_score < 40:
        reasons.append(f"ESG Guardian {esg_guardian_score}/100 (< 40)")
    status = "tripped" if reasons else ("passed" if checks else "unverified")
    return {"status": status, "reasons": reasons, "checked": checks}


def judge_verdict(e: Dict[str, Any], scores: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    bull, bear = scores["bull"]["score"], scores["bear"]["score"]
    net = bull - bear
    pos = g(e, "range_52w", "position_pct")
    rvol = g(e, "technicals", "rvol")
    leadership = (pos is not None and pos >= 60) or (rvol is not None and rvol >= 2.0)
    gate = governance_gate(e, scores["esg_guardian"]["score"])
    composite = round(sum(scores[k]["score"] * w for k, w in COMPOSITE_WEIGHTS.items()))

    path = [
        {"test": "Governance gate tripped?", "detail": "; ".join(gate["reasons"]) or f"status: {gate['status']}",
         "result": gate["status"] == "tripped"},
        {"test": "Net ≥ +25 and price leadership?",
         "detail": (f"net {net:+d}; leadership {'yes' if leadership else 'no'} "
                    f"(52w position {f'{pos:.0f}%' if pos is not None else 'n/a'}"),
         "result": None},
        {"test": "Net ≤ −15?", "detail": f"net {net:+d}", "result": None},
        {"test": "Otherwise", "detail": "WATCH", "result": None},
    ]
    path[1]["detail"] += f", RVOL {rvol:.1f}x)" if rvol is not None else ", RVOL n/a)"
    if gate["status"] == "tripped":
        verdict = "AVOID" if net < 0 else "WATCH"
        winner = "Bear"
        confidence = 6
        rationale = (f"Governance gate tripped ({'; '.join(gate['reasons'])}). "
                     f"Bull {bull} vs Bear {bear} would otherwise read net {net:+d}; capped at {verdict}.")
        catalyst = gate["reasons"][0]
    elif net >= 25 and leadership:
        verdict, winner = "BUY", "Bull"
        confidence = max(7, min(10, round(4 + net / 14)))
        lead = f"{pos:.0f}% of 52-week range" if pos is not None and pos >= 60 else f"{rvol:.1f}x volume"
        rationale = f"Bull {bull} beats Bear {bear} by {net} points with leadership confirmed ({lead})."
        catalyst = scores["bull"]["reasons"][0]
    elif net <= -15:
        verdict, winner = "AVOID", "Bear"
        confidence = max(6, min(9, round(4 + abs(net) / 14)))
        rationale = f"Bear {bear} outweighs Bull {bull} (net {net:+d}). Main risk: {scores['bear']['reasons'][0]}."
        catalyst = scores["bear"]["reasons"][0]
    else:
        verdict = "WATCH"
        winner = "Bull" if net >= 0 else "Bear"
        confidence = max(4, min(6, round(4 + abs(net) / 20)))
        if net >= 25 and not leadership:
            why = "the bull case is strong but price leadership is missing (below 60% of the 52-week range and volume under 2x)"
        else:
            why = "neither side has a decisive edge"
        rationale = f"Bull {bull} vs Bear {bear} (net {net:+d}): {why}."
        catalyst = scores["bull"]["reasons"][0] if net >= 0 else scores["bear"]["reasons"][0]

    taken = 0 if gate["status"] == "tripped" else 1 if (net >= 25 and leadership) else 2 if net <= -15 else 3
    for i, st in enumerate(path):
        if i < taken:
            st["result"] = False
        elif i == taken:
            st["result"] = True
            st["outcome"] = verdict
    contributions = [{"agent": k, "score": scores[k]["score"], "weight": w,
                      "points": round(scores[k]["score"] * w, 1)} for k, w in COMPOSITE_WEIGHTS.items()]

    coverage = round(sum(s["coverage"] for s in scores.values()) / len(scores), 2)
    penalties = []
    if coverage < 0.6:
        confidence -= 1
        penalties.append(f"only {coverage:.0%} of scoring inputs available")
    if gate["status"] == "unverified" and verdict == "BUY":
        confidence -= 1
        penalties.append("governance could not be verified")
    confidence = max(1, min(10, confidence))

    return {
        "winner": winner, "verdict": verdict, "confidence": confidence,
        "rationale": rationale, "key_catalyst": catalyst,
        "bull_score": bull, "bear_score": bear, "net": net,
        "composite": composite, "leadership": leadership,
        "gate": gate, "data_coverage": coverage, "confidence_penalties": penalties,
        "engine": "deterministic",
        "decision_path": path, "composite_parts": contributions,
        "leadership_inputs": {"position_52w": pos, "rvol": rvol, "rule": "≥ 60% of the 52-week range, or completed-session RVOL ≥ 2.0x"},
        "gate_rules": ["promoter pledge > 15%", "promoter holding cut ≥ 5 pts in a year",
                       "curated governance pillar < 45", "ESG Guardian score < 40"],
    }


def build_evidence(bundle: Dict[str, Any]) -> Dict[str, Any]:
    """Flatten the data bundle into what the agents read."""
    e = dict(bundle)
    me_pe = g(bundle, "valuation", "pe")
    med = next((row["peer_median"] for row in g(bundle, "valuation", "matrix", default=[]) if row["key"] == "pe"), None)
    e["valuation_vs_peers"] = {
        "pe_premium_pct": round((me_pe - med) / med * 100, 1) if me_pe and med and me_pe > 0 and med > 0 else None
    }
    sector = (bundle.get("sector") or "") + " " + (bundle.get("industry") or "")
    e["is_financial"] = any(w in sector.lower() for w in ("financial", "bank", "insurance", "credit", "capital markets"))
    return e


def evaluate_deterministic(bundle: Dict[str, Any]) -> Dict[str, Any]:
    e = build_evidence(bundle)
    scores = {
        "scout": score_scout(e),
        "technician": score_technician(e),
        "fundamentalist": score_fundamentalist(e),
        "newsdesk": score_newsdesk(e),
        "esg_guardian": score_esg_guardian(e),
    }
    e["esg_guardian_score"] = scores["esg_guardian"]["score"]
    scores["bull"] = score_bull(e)
    scores["bear"] = score_bear(e)
    verdict = judge_verdict(e, scores)
    scores["judge"] = {
        "score": verdict["composite"],
        "reasons": [f"{verdict['verdict']} · net {verdict['net']:+d} · gate {verdict['gate']['status']}"],
        "factors": [], "checks": [], "coverage": verdict["data_coverage"], "untested": [],
        "role": AGENT_ROLE["judge"], "base": None,
    }
    return {"scores": scores, "verdict": verdict}


# ---------------------------------------------------------------------------
# Grounding check for LLM-written text
# ---------------------------------------------------------------------------
NUM_RE = re.compile(r"(?<![\w.])[-+]?\d[\d,]*\.?\d*")
GROUNDING_FIELDS = [
    ("price", "live"), ("price", "day_change_pct"), ("range_52w", "high"), ("range_52w", "low"),
    ("range_52w", "position_pct"), ("range_52w", "pct_from_high"), ("valuation", "pe"), ("valuation", "pb"),
    ("valuation", "ev_ebitda"), ("technicals", "rsi14"), ("technicals", "rvol"), ("technicals", "ret_1m"),
    ("technicals", "ret_3m"), ("technicals", "ret_1y"), ("analyst", "target_mean"), ("analyst", "upside_pct"),
    ("analyst", "buy_pct"), ("ratios", "roe"), ("ratios", "roce"), ("ratios", "revenue_growth"),
    ("ratios", "eps_growth"), ("ratios", "ebitda_margin"), ("ratios", "net_margin"), ("ratios", "debt_to_equity"),
    ("governance", "pledge_pct"), ("governance", "promoter_pct"), ("esg", "esg_score"), ("esg", "risk_score"),
]


def grounding_values(bundle: Dict[str, Any], analysis: Optional[Dict[str, Any]] = None) -> Set[float]:
    vals: Set[float] = set()
    for path in GROUNDING_FIELDS:
        v = g(bundle, *path)
        if isinstance(v, (int, float)):
            vals.add(float(v))
    if analysis:
        for s in analysis.get("scores", {}).values():
            if isinstance(s.get("score"), (int, float)):
                vals.add(float(s["score"]))
        fv = analysis.get("fair_value") or {}
        for k in ("value", "buy_below", "sell_above", "upside_pct", "margin_of_safety"):
            if isinstance(fv.get(k), (int, float)):
                vals.add(float(fv[k]))
        for k, v in ((analysis.get("decision") or {}).get("scores") or {}).items():
            if isinstance(v, (int, float)):
                vals.add(float(v))
        v = analysis.get("verdict", {})
        for k in ("bull_score", "bear_score", "net", "confidence", "composite"):
            if isinstance(v.get(k), (int, float)):
                vals.add(float(v[k]))
    return vals


def verify_grounding(bundle: Dict[str, Any], text: str, analysis: Optional[Dict[str, Any]] = None
                     ) -> Tuple[bool, List[str]]:
    """Every number in ``text`` must match a named evidence field (2% / 0.15 tolerance)."""
    allowed = grounding_values(bundle, analysis)
    bad = []
    for m in NUM_RE.findall(text):
        try:
            n = float(m.replace(",", ""))
        except ValueError:
            continue
        if n in (0, 1, 2, 3, 4, 5, 10, 14, 20, 50, 52, 100, 200):  # counts, indicator lengths
            continue
        if not any(abs(abs(n) - abs(a)) <= max(0.15, abs(a) * 0.02) for a in allowed):
            bad.append(m)
    return len(bad) == 0, bad
