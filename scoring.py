"""Alpha Sentinel Multi-Agent Institutional Scoring & Debate Engine.
Evaluates 7 named analytical agents: Scout, Technician, Fundamentalist, Newsdesk, Bull, Bear, and Judge.
Produces grounded conviction scores (0-100), key thesis drivers, and final institutional verdicts.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Set, Tuple


def _safe_get(d: Dict, *keys, default=None):
    curr = d
    for k in keys:
        if not isinstance(curr, dict):
            return default
        curr = curr.get(k)
        if curr is None:
            return default
    return curr


def score_scout(evidence: Dict[str, Any]) -> Dict[str, Any]:
    """Scout evaluates market momentum rank, RVOL surge, and universe leadership."""
    reasons: List[str] = []
    score = 50.0

    rvol = _safe_get(evidence, "technicals", "rvol", default=1.0)
    pos_52w = _safe_get(evidence, "range_52w", "position_pct", default=50.0)
    day_chg = _safe_get(evidence, "price", "day_change_pct", default=0.0)

    if rvol >= 3.0:
        score += 20
        reasons.append(f"Institutional volume surge ({rvol:.1f}x RVOL)")
    elif rvol >= 1.5:
        score += 10
        reasons.append(f"Active volume expansion ({rvol:.1f}x RVOL)")

    if pos_52w >= 85:
        score += 15
        reasons.append(f"52-week high momentum ({pos_52w:.1f}% range)")
    elif pos_52w < 30:
        score -= 15
        reasons.append(f"Laggard near 52w low ({pos_52w:.1f}%)")

    if day_chg > 2.0:
        score += 10
        reasons.append(f"Strong day momentum (+{day_chg:.2f}%)")

    final_score = int(max(10, min(95, round(score))))
    if not reasons:
        reasons.append("Standard market momentum profile")

    return {"score": final_score, "reasons": reasons}


def score_technician(evidence: Dict[str, Any]) -> Dict[str, Any]:
    """Technician reads price action, RSI, moving averages (SMA20/50), and volume."""
    reasons: List[str] = []
    score = 50.0

    tech = evidence.get("technicals") or {}
    rsi = tech.get("rsi14", 50.0)
    trend = tech.get("trend", "neutral")
    sma20_pct = tech.get("price_vs_sma20", 0.0)
    sma50_pct = tech.get("price_vs_sma50", 0.0)
    day_pos = tech.get("day_range_pos", 50.0)

    if trend == "bullish":
        score += 15
        reasons.append(f"Bullish alignment: Price above SMA20 ({sma20_pct:+.1f}%) and SMA50")
    elif trend == "bearish":
        score -= 18
        reasons.append(f"Bearish breakdown: Price below SMA20 ({sma20_pct:+.1f}%)")

    if 55 <= rsi <= 72:
        score += 12
        reasons.append(f"RSI bullish momentum zone ({rsi:.1f})")
    elif rsi > 78:
        score -= 5
        reasons.append(f"RSI overbought caution ({rsi:.1f})")
    elif rsi < 35:
        score -= 12
        reasons.append(f"RSI oversold weakness ({rsi:.1f})")

    if day_pos >= 75:
        score += 8
        reasons.append(f"Intraday closing strength near day high ({day_pos:.0f}%)")

    final_score = int(max(10, min(95, round(score))))
    if not reasons:
        reasons.append("Consolidating within standard moving average bands")

    return {"score": final_score, "reasons": reasons}


def score_fundamentalist(evidence: Dict[str, Any]) -> Dict[str, Any]:
    """Fundamentalist weighs valuation, capital efficiency, management quality, and analyst consensus."""
    reasons: List[str] = []
    score = 50.0

    val = evidence.get("valuation") or {}
    pe = val.get("pe")
    roe = val.get("roe")
    roce = val.get("roce")

    mgmt = evidence.get("management", {}).get("qualitative", {})
    cap_alloc = mgmt.get("capital_allocation_score")
    prom_integrity = mgmt.get("promoter_integrity_score")

    analyst = evidence.get("analyst") or {}
    upside = analyst.get("upside_pct", 0.0)
    buy_pct = analyst.get("buy_pct", 60)
    num_analysts = analyst.get("num_analysts", 20)

    if roe and roe >= 18.0:
        score += 12
        reasons.append(f"High capital efficiency (ROE {roe:.1f}%, ROCE {roce:.1f}%)")

    if cap_alloc and cap_alloc >= 85:
        score += 8
        reasons.append(f"Exemplary capital allocation track record ({cap_alloc}/100)")
    elif cap_alloc and cap_alloc < 50:
        score -= 10
        reasons.append(f"Dilutive capital allocation history ({cap_alloc}/100)")

    if upside >= 12.0:
        score += 12
        reasons.append(f"Analyst target upside of {upside:+.1f}% ({num_analysts} coverage)")
    elif upside < 0:
        score -= 12
        reasons.append(f"Trading above consensus target ({upside:.1f}%)")

    if buy_pct >= 75:
        score += 8
        reasons.append(f"{buy_pct}% Buy recommendations from institutional brokers")

    final_score = int(max(10, min(95, round(score))))
    if not reasons:
        reasons.append("Balanced valuation and return metric profile")

    return {"score": final_score, "reasons": reasons}


def score_newsdesk(evidence: Dict[str, Any]) -> Dict[str, Any]:
    """Newsdesk aggregates live headlines and scores net sentiment tone."""
    reasons: List[str] = []
    score = 50.0

    news = evidence.get("news") or {}
    pos = news.get("positive", 0)
    neg = news.get("negative", 0)
    total = news.get("total", 0)

    if total > 0:
        if pos > neg:
            delta = pos - neg
            score += min(22, delta * 7)
            reasons.append(f"Positive newsflow (+{delta} net positive headlines)")
        elif neg > pos:
            delta = neg - pos
            score -= min(25, delta * 8)
            reasons.append(f"Negative headline drag (-{delta} net negative headlines)")
        else:
            reasons.append(f"Balanced news coverage across {total} articles")
    else:
        reasons.append("No material headline disruptions detected")

    final_score = int(max(10, min(95, round(score))))
    return {"score": final_score, "reasons": reasons}


def score_esg_guardian(evidence: Dict[str, Any]) -> Dict[str, Any]:
    """ESG Guardian evaluates SEBI BRSR compliance, sustainability moats, and management integrity."""
    reasons: List[str] = []
    score = 50.0

    esg = evidence.get("esg") or {}
    mgmt = evidence.get("management") or {}

    esg_score = esg.get("esg_score", 75)
    esg_grade = esg.get("esg_grade", "A")
    pillars = esg.get("pillars") or {}
    env = pillars.get("environmental") or {}
    soc = pillars.get("social") or {}
    gov = pillars.get("governance") or {}

    mgmt_score = mgmt.get("mgmt_score", 75)
    qual = mgmt.get("qualitative") or {}
    red_flags = qual.get("governance_red_flags", [])

    # 1. Environmental BRSR
    renew_pct = env.get("renewable_energy_pct", 0.0)
    if renew_pct >= 40.0:
        score += 8
        reasons.append(f"Strong clean transition ({renew_pct:.1f}% renewable energy mix)")

    # 2. Social BRSR
    csr_spend = soc.get("csr_spend_pct_net_profit", 0.0)
    if csr_spend >= 2.0:
        score += 6
        reasons.append(f"SEBI CSR mandate compliant ({csr_spend:.2f}% net profit spend)")

    # 3. Governance BRSR
    board_indep = gov.get("board_independence_pct", 50.0)
    prom_pledge = gov.get("promoter_pledge_pct", 0.0)
    if board_indep >= 60.0:
        score += 8
        reasons.append(f"High board independence ({board_indep:.1f}%)")
    if prom_pledge == 0.0:
        score += 8
        reasons.append("Pristine zero promoter share pledge")
    elif prom_pledge > 10.0:
        score -= 16
        reasons.append(f"Severe promoter pledge risk ({prom_pledge:.1f}%)")

    # 4. Management qualitative
    if mgmt_score >= 88:
        score += 10
        reasons.append(f"Gold-standard management integrity & capital allocation ({mgmt_score}/100)")
    elif mgmt_score < 60:
        score -= 14
        reasons.append(f"Management scrutiny required ({mgmt_score}/100)")

    if red_flags:
        score -= 10
        reasons.append(f"Governance watchpoint: {red_flags[0]}")

    final_score = int(max(10, min(98, round(score))))
    if not reasons:
        reasons.append(f"Standard BRSR compliance rating (Grade {esg_grade})")

    return {"score": final_score, "reasons": reasons}


def score_bull(evidence: Dict[str, Any]) -> Dict[str, Any]:
    """Bull constructs the actionable case to BUY."""
    reasons: List[str] = []
    score = 30.0

    tech = evidence.get("technicals") or {}
    rvol = tech.get("rvol", 1.0)
    trend = tech.get("trend", "neutral")
    pos_52w = _safe_get(evidence, "range_52w", "position_pct", default=50.0)
    analyst_upside = _safe_get(evidence, "analyst", "upside_pct", default=0.0)
    news_pos = _safe_get(evidence, "news", "positive", default=0)
    news_neg = _safe_get(evidence, "news", "negative", default=0)

    esg_score = _safe_get(evidence, "esg", "esg_score", default=75)
    mgmt_score = _safe_get(evidence, "management", "mgmt_score", default=75)

    if rvol >= 2.5:
        score += 18
        reasons.append(f"Institutional accumulation surge ({rvol:.1f}x RVOL)")
    elif rvol >= 1.4:
        score += 8
        reasons.append(f"Above-average volume participation ({rvol:.1f}x)")

    if trend == "bullish":
        score += 15
        reasons.append("Strong multi-timeframe uptrend above key SMAs")

    if pos_52w >= 80:
        score += 14
        reasons.append(f"Breakout leadership at {pos_52w:.1f}% of 52-week range")

    if analyst_upside >= 10.0:
        score += 12
        reasons.append(f"Significant analyst valuation headroom ({analyst_upside:+.1f}%)")

    if esg_score >= 85 and mgmt_score >= 85:
        score += 10
        reasons.append("High ESG & Management quality premium multiplier")

    if news_pos > news_neg:
        score += 8
        reasons.append("Supportive institutional & operational news catalysts")

    final_score = int(max(10, min(95, round(score))))
    if not reasons:
        reasons.append("Limited bullish catalysts currently observed")

    return {"score": final_score, "reasons": reasons}


def score_bear(evidence: Dict[str, Any]) -> Dict[str, Any]:
    """Bear argues downside risks, drawdowns, and structural threats."""
    reasons: List[str] = []
    score = 25.0

    tech = evidence.get("technicals") or {}
    rvol = tech.get("rvol", 1.0)
    trend = tech.get("trend", "neutral")
    pos_52w = _safe_get(evidence, "range_52w", "position_pct", default=50.0)
    drawdown = _safe_get(evidence, "range_52w", "pct_from_high", default=0.0)
    analyst_upside = _safe_get(evidence, "analyst", "upside_pct", default=10.0)
    news_pos = _safe_get(evidence, "news", "positive", default=0)
    news_neg = _safe_get(evidence, "news", "negative", default=0)

    gov_score = _safe_get(evidence, "esg", "pillars", "governance", "score", default=80)
    prom_pledge = _safe_get(evidence, "esg", "pillars", "governance", "promoter_pledge_pct", default=0.0)
    red_flags = _safe_get(evidence, "management", "qualitative", "governance_red_flags", default=[])

    if trend == "bearish":
        score += 20
        reasons.append("Persistent technical downtrend with lower highs")

    if rvol < 0.9:
        score += 10
        reasons.append(f"Sub-par volume conviction ({rvol:.1f}x RVOL)")

    if drawdown <= -18.0:
        score += 14
        reasons.append(f"Substantial drawdown from 52w peak ({drawdown:.1f}%)")

    if pos_52w < 35:
        score += 12
        reasons.append(f"Lagging near annual low zone ({pos_52w:.1f}% position)")

    if analyst_upside <= 2.0:
        score += 12
        reasons.append(f"Exhausted price target headroom ({analyst_upside:+.1f}%)")

    if prom_pledge > 10.0:
        score += 15
        reasons.append(f"Elevated promoter share pledge risk ({prom_pledge:.1f}%)")

    if gov_score < 50:
        score += 14
        reasons.append(f"Governance deficit & regulatory vulnerability ({gov_score}/100)")

    if red_flags:
        score += 8
        reasons.append(f"Management governance watch: {red_flags[0]}")

    if news_neg > news_pos:
        score += 12
        reasons.append(f"Headline drag with {news_neg} negative developments")

    final_score = int(max(10, min(95, round(score))))
    if not reasons:
        reasons.append("No immediate severe structural downside risks identified")

    return {"score": final_score, "reasons": reasons}


def judge_verdict(evidence: Dict[str, Any], scores: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """Judge weighs all agent inputs and issues final institutional verdict & confidence with Governance Gating."""
    bull_score = scores.get("bull", {}).get("score", 50)
    bear_score = scores.get("bear", {}).get("score", 50)
    net = bull_score - bear_score

    pos_52w = _safe_get(evidence, "range_52w", "position_pct", default=50.0)
    rvol = _safe_get(evidence, "technicals", "rvol", default=1.0)
    leadership = (pos_52w >= 60.0) or (rvol >= 2.2)

    gov_score = _safe_get(evidence, "esg", "pillars", "governance", "score", default=80)
    prom_pledge = _safe_get(evidence, "esg", "pillars", "governance", "promoter_pledge_pct", default=0.0)
    esg_guardian_score = scores.get("esg_guardian", {}).get("score", 75)

    # Governance Risk Gating Check
    has_severe_governance_risk = (gov_score < 45) or (prom_pledge > 15.0) or (esg_guardian_score < 40)

    if net >= 25 and leadership and not has_severe_governance_risk:
        verdict = "BUY"
        winner = "Bull"
        confidence = max(7, min(10, round(4 + (net / 14.0))))
    elif net <= -15 or has_severe_governance_risk:
        if has_severe_governance_risk and net >= 0:
            verdict = "WATCH"
            winner = "Bear"
            confidence = 6
        else:
            verdict = "AVOID"
            winner = "Bear"
            confidence = max(6, min(9, round(4 + (abs(net) / 14.0))))
    else:
        verdict = "WATCH"
        winner = "Bull" if net >= 0 else "Bear"
        confidence = max(4, min(6, round(4 + abs(net) / 20.0)))

    bull_reasons = scores.get("bull", {}).get("reasons", [])
    bear_reasons = scores.get("bear", {}).get("reasons", [])
    esg_reasons = scores.get("esg_guardian", {}).get("reasons", [])

    if has_severe_governance_risk:
        top_cat = bear_reasons[0] if bear_reasons else "Governance risk discount applied"
        rationale = (
            f"Governance Gating Triggered: While Bull case scored {bull_score}/100, "
            f"governance/promoter risk (Governance Score {gov_score}/100) caps conviction to {verdict}."
        )
    elif verdict == "BUY":
        top_cat = bull_reasons[0] if bull_reasons else "Breakout momentum with heavy volume confirmation"
        rationale = (
            f"Bull conviction ({bull_score}/100) dominates Bear risk ({bear_score}/100) with net +{net} edge. "
            f"Leadership confirmed at {pos_52w:.1f}% 52W range with {top_cat}."
        )
    elif verdict == "AVOID":
        top_cat = bear_reasons[0] if bear_reasons else "Persistent downtrend and lack of catalyst"
        rationale = (
            f"Bear pressure ({bear_score}/100) outweighs Bull case ({bull_score}/100). "
            f"Primary risk: {top_cat}."
        )
    else:
        top_cat = bull_reasons[0] if bull_reasons else "Consolidation pattern awaiting volume confirmation"
        rationale = (
            f"Balanced debate (Bull {bull_score} vs Bear {bear_score}, net {net:+d}). "
            f"Setup is constructive but requires breakout confirmation."
        )

    return {
        "winner": winner,
        "verdict": verdict,
        "confidence": confidence,
        "rationale": rationale,
        "key_catalyst": top_cat,
        "bull_score": bull_score,
        "bear_score": bear_score,
        "net": net,
        "engine": "deterministic",
    }


def evaluate_deterministic(evidence: Dict[str, Any]) -> Dict[str, Any]:
    """Run full deterministic evaluation across all 8 named agents (including ESG Guardian)."""
    scores = {
        "scout": score_scout(evidence),
        "technician": score_technician(evidence),
        "fundamentalist": score_fundamentalist(evidence),
        "newsdesk": score_newsdesk(evidence),
        "esg_guardian": score_esg_guardian(evidence),
        "bull": score_bull(evidence),
        "bear": score_bear(evidence),
    }
    verdict = judge_verdict(evidence, scores)
    return {
        "scores": scores,
        "verdict": verdict,
    }


def extract_numbers(text: str) -> Set[float]:
    matches = re.findall(r"[-+]?\d*\.?\d+", text)
    nums = set()
    for m in matches:
        try:
            nums.add(round(float(m), 2))
        except ValueError:
            pass
    return nums


def collect_evidence_numbers(evidence: Dict[str, Any]) -> Set[float]:
    nums: Set[float] = set()
    def _walk(obj):
        if isinstance(obj, (int, float)):
            nums.add(round(float(obj), 2))
        elif isinstance(obj, dict):
            for v in obj.values():
                _walk(v)
        elif isinstance(obj, list):
            for item in obj:
                _walk(item)
    _walk(evidence)
    return nums


def verify_grounding(evidence: Dict[str, Any], text_to_check: str) -> Tuple[bool, List[str]]:
    cited = extract_numbers(text_to_check)
    evidence_nums = collect_evidence_numbers(evidence)
    allowed = {0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 100.0, 50.0, 20.0, 50.0}
    ungrounded = []

    for num in cited:
        if num in allowed:
            continue
        found = any(abs(num - ev_num) < 0.1 for ev_num in evidence_nums)
        if not found:
            ungrounded.append(str(num))

    return len(ungrounded) == 0, ungrounded
