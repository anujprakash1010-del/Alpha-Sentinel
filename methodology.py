"""Alpha Sentinel Rating - how a company gets BUY, WATCH or SELL.

The method combines what the best-known rating systems measure, so no single
style decides the call:

  Morningstar     fair value from cash flows, an uncertainty band and a
                  margin of safety before a stock counts as cheap
  Seeking Alpha   factor grades scored against sector peers, not the market
  Value Research  quality, growth, valuation and momentum as separate scores
  Trendlyne DVM   durability / valuation / momentum combinations as styles
  Motilal QGLP    quality, growth, longevity of returns, reasonable price
  IBD CAN SLIM    quarterly earnings, relative strength, institutional
                  sponsorship and the market's direction
  Zacks           direction of analyst earnings-estimate revisions
  Piotroski /     accounting forensics: financial strength, bankruptcy
  Altman/Beneish  risk and earnings-manipulation risk
  Top-down        sector strength vs NIFTY and how rates, the rupee and
                  crude hit the company's sector

Each of eight pillars is a 0-100 score built from named metrics. A metric is
scored against fixed anchors for its sector type (absolute) and, when at least
three peers report it, against those peers (percentile); the two are averaged.
Missing data is skipped and lowers coverage; it is never filled in.

  Long-term score  = quality, growth, valuation, financial health, governance
  Short-term score = momentum, estimate revisions, market & sector
  Sentinel score   = 50% long-term + 50% short-term (v5.1, set by the backtest)

The verdict then applies explicit rules and red-flag gates (see decide()).
"""
from __future__ import annotations

import math
import statistics
from typing import Any, Dict, List, Optional, Tuple

from macro import EQUITY_RISK_PREMIUM, RISK_FREE

ENGINE = "Sentinel Rating v5.1"

SOURCES = [
    {"name": "Morningstar", "idea": "Fair value, uncertainty rating and margin of safety"},
    {"name": "Seeking Alpha Quant", "idea": "Factor grades measured against sector peers"},
    {"name": "Value Research", "idea": "Separate quality, growth, valuation and momentum scores"},
    {"name": "Trendlyne DVM", "idea": "Durability, valuation and momentum combinations"},
    {"name": "Motilal Oswal QGLP", "idea": "Quality, growth, longevity and reasonable price"},
    {"name": "IBD CAN SLIM", "idea": "Quarterly earnings, relative strength, institutions, market direction"},
    {"name": "Zacks Rank", "idea": "Direction of analyst earnings-estimate revisions"},
    {"name": "Piotroski, Altman, Beneish", "idea": "Accounting strength, distress and manipulation checks"},
    {"name": "Top-down sector rotation", "idea": "Sector strength vs NIFTY and macro sensitivity"},
]

PILLARS = {
    "quality":    {"name": "Quality", "q": "Is this a good business?"},
    "growth":     {"name": "Growth", "q": "Is it getting bigger and more profitable?"},
    "valuation":  {"name": "Valuation", "q": "Is the price reasonable for what you get?"},
    "health":     {"name": "Financial health", "q": "Can the balance sheet take a bad year?"},
    "governance": {"name": "Governance & ownership", "q": "Can you trust who runs and owns it?"},
    "momentum":   {"name": "Momentum", "q": "Is the market already rewarding it?"},
    "revisions":  {"name": "Estimates & sentiment", "q": "Are expectations rising or falling?"},
    "macro":      {"name": "Market & sector", "q": "Is the backdrop helping or hurting?"},
}
# v5.1 weights, recalibrated on the walk-forward backtest (backtest.py, 2017-2026):
# momentum, growth and valuation predicted the next 3-12 months' returns against
# NIFTY; quality and balance-sheet health did not raise returns but did cut the
# odds of a large loss, so they keep a smaller weight and act through the gates.
LT_WEIGHTS = {"quality": 0.20, "growth": 0.30, "valuation": 0.30, "health": 0.08, "governance": 0.12}
ST_WEIGHTS = {"momentum": 0.60, "revisions": 0.25, "macro": 0.15}
BLEND = {"long_term": 0.50, "short_term": 0.50}

# Absolute anchors (poor, great) per sector type. Peers then refine the view.
PROFILES = {
    "default":   {"roe": (8, 22), "roce": (8, 25), "net_margin": (3, 15), "de": (1.5, 0.1), "icr": (1.5, 10),
                  "cr": (0.8, 2.0), "pe": (60, 12), "ev_ebitda": (35, 8), "pb": (10, 1.5)},
    "financial": {"roe": (8, 18), "roa": (0.5, 2.0), "net_margin": (5, 25), "pe": (40, 9), "pb": (5, 1.0)},
    "utility":   {"roe": (7, 16), "roce": (6, 15), "net_margin": (4, 15), "de": (3.0, 0.6), "icr": (1.3, 5),
                  "cr": (0.6, 1.5), "pe": (40, 10), "ev_ebitda": (20, 7), "pb": (6, 1.2)},
    "it":        {"roe": (12, 30), "roce": (15, 40), "net_margin": (8, 22), "de": (0.6, 0.0), "icr": (5, 40),
                  "cr": (1.0, 3.0), "pe": (55, 15), "ev_ebitda": (35, 10), "pb": (15, 3)},
}


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def g(d: Any, *keys, default=None):
    cur = d
    for k in keys:
        if not isinstance(cur, dict):
            return default
        cur = cur.get(k)
        if cur is None:
            return default
    return cur


def lin(v: float, poor: float, great: float) -> float:
    """0 at `poor`, 100 at `great`, straight line between, clamped. Works either direction."""
    if great == poor:
        return 50.0
    return max(0.0, min(100.0, (v - poor) / (great - poor) * 100))


def peer_pct(v: float, vals: List[float], higher_better: bool) -> Optional[float]:
    vals = [x for x in vals if x is not None]
    if len(vals) < 3:
        return None
    beat = sum(1 for x in vals if (x < v if higher_better else x > v))
    ties = sum(1 for x in vals if x == v)
    return round((beat + 0.5 * ties) / len(vals) * 100, 1)


def fmt(v: Any, unit: str = "") -> str:
    if v is None:
        return "—"
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, (int, float)):
        if unit == "%":
            return f"{v:+.1f}%"
        if unit == "x":
            return f"{v:.1f}x"
        if unit == "₹":
            return f"₹{v:,.2f}"
        return f"{v:,.2f}" if abs(v) < 100 else f"{v:,.0f}"
    return str(v)


def fmt_plain_pct(v: Optional[float]) -> str:
    return "—" if v is None else f"{v:.1f}%"


class Pillar:
    def __init__(self, key: str):
        self.key = key
        self.metrics: List[Dict[str, Any]] = []

    def add(self, label: str, value: Optional[float], *, poor: float, great: float, weight: float = 1.0,
            display: Optional[str] = None, peers: Optional[List[float]] = None, higher_better: Optional[bool] = None,
            note: str = "", rule: str = "") -> None:
        hb = (great > poor) if higher_better is None else higher_better
        if value is None or (isinstance(value, float) and math.isnan(value)):
            self.metrics.append({"label": label, "value": None, "display": "—", "score": None, "weight": weight,
                                 "status": "untested", "note": note or "data not available", "rule": rule})
            return
        a = lin(value, poor, great)
        p = peer_pct(value, peers or [], hb) if peers is not None else None
        score = a if p is None else 0.5 * a + 0.5 * p
        self.metrics.append({
            "label": label, "value": round(value, 3) if isinstance(value, float) else value,
            "display": display if display is not None else fmt(value),
            "abs_score": round(a), "peer_pct": p, "peer_n": len([x for x in (peers or []) if x is not None]),
            "peer_median": round(statistics.median([x for x in peers if x is not None]), 2)
            if peers and len([x for x in peers if x is not None]) >= 2 else None,
            "score": round(score), "weight": weight, "status": "scored",
            "anchors": [poor, great], "note": note, "rule": rule or f"scores 0 at {poor:g}, 100 at {great:g}",
        })

    def flag(self, label: str, ok: Optional[bool], points: float, display: str, note: str = "", weight: float = 1.0) -> None:
        """A pass/fail check scored 100 / 0 (or skipped)."""
        if ok is None:
            self.metrics.append({"label": label, "value": None, "display": "—", "score": None, "weight": weight,
                                 "status": "untested", "note": note or "data not available"})
            return
        self.metrics.append({"label": label, "value": ok, "display": display, "score": points if ok else 100 - points,
                             "weight": weight, "status": "scored", "note": note, "abs_score": points if ok else 100 - points})

    def result(self) -> Dict[str, Any]:
        scored = [m for m in self.metrics if m["score"] is not None]
        total_w = sum(m["weight"] for m in self.metrics) or 1
        got_w = sum(m["weight"] for m in scored)
        score = round(sum(m["score"] * m["weight"] for m in scored) / got_w) if scored else None
        for m in scored:
            m["impact"] = round((m["score"] - 50) * m["weight"] / got_w, 1)
        best = sorted(scored, key=lambda m: -m["impact"])
        return {"key": self.key, **PILLARS[self.key], "score": score, "coverage": round(got_w / total_w, 2),
                "metrics": self.metrics,
                "strengths": [m["label"] for m in best if m["impact"] > 2][:3],
                "weaknesses": [m["label"] for m in reversed(best) if m["impact"] < -2][:3]}


def grade(score: Optional[float]) -> str:
    if score is None:
        return "n/a"
    for cut, gr in ((85, "A+"), (75, "A"), (65, "B+"), (55, "B"), (45, "C"), (35, "D")):
        if score >= cut:
            return gr
    return "F"


# ---------------------------------------------------------------------------
# context
# ---------------------------------------------------------------------------
def profile_for(b: Dict[str, Any]) -> Tuple[str, Dict[str, Tuple[float, float]]]:
    if b.get("is_financial"):
        return "financial", PROFILES["financial"]
    key = g(b, "macro", "sector_key")
    txt = f"{b.get('sector') or ''} {b.get('industry') or ''}".lower()
    if "utilit" in txt or "power" in txt or "infrastructure operations" in txt:
        return "utility", PROFILES["utility"]
    if key == "it":
        return "it", PROFILES["it"]
    return "default", PROFILES["default"]


def peer_vals(b: Dict[str, Any], key: str, positive_only: bool = False) -> List[float]:
    out = []
    for p in b.get("peers") or []:
        v = p.get(key)
        if v is None:
            continue
        if positive_only and v <= 0:
            continue
        out.append(v)
    return out


def institutions_change(b: Dict[str, Any]) -> Optional[float]:
    """FII + mutual fund + insurance holding change over ~4 quarters (percentage points)."""
    rows = g(b, "governance", "shareholding") or []
    with_bd = [r for r in rows if r.get("breakdown")]
    if len(with_bd) < 2:
        return None
    latest, base = with_bd[0]["breakdown"], with_bd[min(4, len(with_bd) - 1)]["breakdown"]

    def inst(bd):
        vals = [bd.get(k) for k in ("fii", "mf", "insurance", "other_dii")]
        vals = [v for v in vals if v is not None]
        return sum(vals) if vals else None
    a, c = inst(latest), inst(base)
    return round(a - c, 2) if a is not None and c is not None else None


# ---------------------------------------------------------------------------
# fair value (Morningstar-style: several methods, an uncertainty band, a margin of safety)
# ---------------------------------------------------------------------------
def fair_value(b: Dict[str, Any], quality_score: Optional[float]) -> Dict[str, Any]:
    price = g(b, "price", "live")
    ps = b.get("per_share") or {}
    r = b.get("ratios") or {}
    eps = ps.get("eps_ttm")
    bvps = ps.get("bvps")
    beta = g(b, "valuation", "beta")
    beta_used = min(1.6, max(0.7, beta)) if isinstance(beta, (int, float)) else 1.0
    ke = (RISK_FREE + beta_used * EQUITY_RISK_PREMIUM) / 100
    q_adj = 1 + ((quality_score or 50) - 50) / 250  # +/-20% for the best / worst businesses
    methods: List[Dict[str, Any]] = []

    # 1. two-stage earnings model (sustainable growth, reinvestment-adjusted)
    g_hist = [x for x in (r.get("revenue_cagr_3y"), r.get("eps_growth"), r.get("revenue_growth")) if x is not None]
    g_fwd = ps.get("earnings_growth_fwd")
    g_fwd = g_fwd * 100 if isinstance(g_fwd, (int, float)) and abs(g_fwd) < 5 else None
    cand = ([statistics.median(g_hist)] if g_hist else []) + ([g_fwd] if g_fwd is not None else [])
    roe = r.get("roe_ttm") if r.get("roe_ttm") is not None else r.get("roe")
    if eps and eps > 0 and cand:
        g1 = max(0.0, min(22.0, statistics.mean(cand))) / 100
        gt = 0.055
        roe_used = max(0.08, min(0.45, (roe or 15) / 100))
        payout1 = max(0.15, 1 - g1 / roe_used)   # cash left after funding growth
        payout_t = max(0.4, 1 - gt / roe_used)
        val, e, steps = 0.0, eps, []
        for yr in range(1, 11):
            gy = g1 if yr <= 5 else g1 + (gt - g1) * (yr - 5) / 5
            e *= 1 + gy
            po = payout1 if yr <= 5 else payout1 + (payout_t - payout1) * (yr - 5) / 5
            val += e * po / (1 + ke) ** yr
        tv = e * (1 + gt) * payout_t / (ke - gt) / (1 + ke) ** 10
        dcf = val + tv
        methods.append({"key": "dcf", "name": "Earnings model (2-stage)", "value": round(dcf, 2), "weight": 0.35,
                        "inputs": {"EPS (TTM)": eps, "growth yrs 1-5": f"{g1 * 100:.1f}%", "terminal growth": "5.5%",
                                   "cost of equity": f"{ke * 100:.1f}%", "beta used": round(beta_used, 2),
                                   "payout after reinvestment": f"{payout1 * 100:.0f}%"}})
    # 2. peer P/E, adjusted for quality
    pe_peers = peer_vals(b, "pe", positive_only=True)
    if eps and eps > 0 and len(pe_peers) >= 2:
        med = statistics.median(pe_peers)
        methods.append({"key": "pe", "name": "Peer P/E", "value": round(eps * med * q_adj, 2), "weight": 0.25,
                        "inputs": {"EPS (TTM)": eps, "peer median P/E": round(med, 1), "quality adjustment": f"{(q_adj - 1) * 100:+.0f}%"}})
    # 3. P/B for financials (justified by ROE vs peers) / EV/EBITDA for the rest
    if b.get("is_financial"):
        pb_peers = peer_vals(b, "pb", positive_only=True)
        roe_peers = peer_vals(b, "roe")
        if bvps and bvps > 0 and len(pb_peers) >= 2:
            med = statistics.median(pb_peers)
            rel = (roe / statistics.median(roe_peers)) if roe and len(roe_peers) >= 2 and statistics.median(roe_peers) > 0 else 1
            rel = max(0.6, min(1.6, rel))
            methods.append({"key": "pb", "name": "Peer P/B (ROE-justified)", "value": round(bvps * med * rel, 2), "weight": 0.3,
                            "inputs": {"book value / share": bvps, "peer median P/B": round(med, 2), "ROE vs peers": f"{rel:.2f}x"}})
    else:
        ev_peers = peer_vals(b, "ev_ebitda", positive_only=True)
        ebitda, debt, cash, shares = ps.get("ebitda"), ps.get("total_debt"), ps.get("total_cash"), ps.get("shares")
        if ebitda and ebitda > 0 and shares and len(ev_peers) >= 2:
            med = statistics.median(ev_peers)
            eq = ebitda * med * q_adj - (debt or 0) + (cash or 0)
            if eq > 0:
                methods.append({"key": "ev", "name": "Peer EV/EBITDA", "value": round(eq / shares, 2), "weight": 0.2,
                                "inputs": {"EBITDA": round(ebitda / 1e7), "peer median EV/EBITDA": round(med, 1),
                                           "net debt (₹ cr)": round(((debt or 0) - (cash or 0)) / 1e7)}})
    # 4. analysts' mean target (lower weight: it is someone else's estimate)
    tgt = g(b, "analyst", "target_mean")
    n_an = g(b, "analyst", "num_analysts") or 0
    if tgt and n_an >= 3:
        methods.append({"key": "analyst", "name": "Analyst mean target", "value": round(tgt, 2), "weight": 0.15,
                        "inputs": {"analysts": n_an}})

    if not methods or not price:
        return {"available": False, "methods": methods, "note": "not enough earnings or peer data for a fair value"}
    med_all = statistics.median([m["value"] for m in methods])
    for m in methods:
        m["used"] = 0.4 * med_all <= m["value"] <= 2.5 * med_all  # drop wild outliers
    used = [m for m in methods if m["used"]]
    wsum = sum(m["weight"] for m in used)
    fv = sum(m["value"] * m["weight"] for m in used) / wsum
    vals = [m["value"] for m in used]
    cv = (statistics.pstdev(vals) / statistics.mean(vals)) if len(vals) > 1 else 0.35
    vol = g(b, "technicals", "volatility_ann") or 30
    if (eps is not None and eps <= 0) or vol > 45 or cv > 0.5:
        unc, mos = "Very high", 0.45
    elif vol > 33 or cv > 0.3:
        unc, mos = "High", 0.35
    elif vol > 22 or cv > 0.18:
        unc, mos = "Medium", 0.25
    else:
        unc, mos = "Low", 0.15
    p_fv = price / fv
    if p_fv <= 1 - mos:
        band = "Undervalued"
    elif p_fv <= 1 - mos / 2.5:
        band = "Modestly undervalued"
    elif p_fv <= 1 + mos / 2:
        band = "Fairly valued"
    elif p_fv <= 1 + mos * 1.2:
        band = "Modestly overvalued"
    else:
        band = "Overvalued"
    return {"available": True, "value": round(fv, 2), "price": price, "price_to_fv": round(p_fv, 2),
            "upside_pct": round((fv / price - 1) * 100, 1), "uncertainty": unc, "margin_of_safety": int(mos * 100),
            "buy_below": round(fv * (1 - mos), 2), "sell_above": round(fv * (1 + mos * 1.2), 2),
            "band": band, "dispersion": round(cv, 2), "methods": methods,
            "cost_of_equity": round(ke * 100, 1)}


# ---------------------------------------------------------------------------
# the eight pillars
# ---------------------------------------------------------------------------
def pillar_quality(b, prof) -> Dict[str, Any]:
    p = Pillar("quality")
    r, f, fin = b.get("ratios") or {}, b.get("forensics") or {}, b.get("is_financial")
    hist = f.get("history") or {}
    roe = r.get("roe_ttm") if r.get("roe_ttm") is not None else r.get("roe")
    p.add("Return on equity", roe, poor=prof["roe"][0], great=prof["roe"][1], weight=2,
          display=fmt_plain_pct(roe), peers=peer_vals(b, "roe"), rule=f"{prof['roe'][0]}% poor → {prof['roe'][1]}% excellent",
          note="trailing twelve months, same basis as the peers")
    if fin:
        p.add("Return on assets", hist.get("roa"), poor=prof["roa"][0], great=prof["roa"][1], weight=1.5,
              display=fmt_plain_pct(hist.get("roa")), rule=f"{prof['roa'][0]}% poor → {prof['roa'][1]}% excellent (lenders)")
    else:
        p.add("Return on capital employed", r.get("roce"), poor=prof["roce"][0], great=prof["roce"][1], weight=2,
              display=fmt_plain_pct(r.get("roce")), rule=f"{prof['roce'][0]}% poor → {prof['roce'][1]}% excellent")
        coe = RISK_FREE + EQUITY_RISK_PREMIUM
        spread = (r.get("roce") - coe) if r.get("roce") is not None else None
        p.add("Returns above cost of capital (moat proxy)", spread, poor=-4, great=12, weight=1,
              display=f"{spread:+.1f} pts" if spread is not None else "—",
              note=f"ROCE minus an assumed {coe:.1f}% cost of capital; durable excess returns signal a moat")
    p.add("Lowest ROE in the last 3-4 years", hist.get("roe_min"), poor=prof["roe"][0] - 4, great=prof["roe"][1] - 4,
          weight=1.2, display=fmt_plain_pct(hist.get("roe_min")), note="longevity: a good year is easy, a good decade is rare")
    nm = r.get("net_margin_ttm") if r.get("net_margin_ttm") is not None else r.get("net_margin")
    p.add("Net margin", nm, poor=prof["net_margin"][0], great=prof["net_margin"][1], weight=1,
          display=fmt_plain_pct(nm), peers=peer_vals(b, "net_margin"))
    if not fin:
        p.add("Cash conversion (CFO / profit)", r.get("cfo_to_pat"), poor=0.5, great=1.1, weight=1.2,
              display=fmt(r.get("cfo_to_pat")), note="profits that turn into cash are real profits")
    pio = f.get("piotroski") or {}
    p.add("Piotroski F-score", pio.get("score") if pio.get("available") else None, poor=2, great=8, weight=1.3,
          display=f"{pio.get('score')}/9" if pio.get("available") else "—", note="nine accounting strength tests")
    ms = hist.get("margin_stdev")
    p.add("Margin stability", ms, poor=6, great=0.8, weight=0.6, display=f"±{ms:.1f} pts" if ms is not None else "—",
          higher_better=False, note="standard deviation of net margin over 3-4 years")
    return p.result()


def pillar_growth(b, prof) -> Dict[str, Any]:
    p = Pillar("growth")
    r, f = b.get("ratios") or {}, b.get("forensics") or {}
    hist = f.get("history") or {}
    p.add("Revenue growth (last year)", r.get("revenue_growth"), poor=0, great=20, weight=1.2,
          display=fmt(r.get("revenue_growth"), "%"), peers=peer_vals(b, "rev_growth"))
    p.add("Revenue growth (3-year CAGR)", r.get("revenue_cagr_3y"), poor=0, great=18, weight=1.5,
          display=fmt(r.get("revenue_cagr_3y"), "%"))
    p.add("EPS growth (last year)", r.get("eps_growth"), poor=-5, great=25, weight=1.3,
          display=fmt(r.get("eps_growth"), "%"), peers=peer_vals(b, "earn_growth"))
    p.add("Latest quarter revenue vs a year ago", hist.get("q_rev_yoy"), poor=0, great=20, weight=1,
          display=fmt(hist.get("q_rev_yoy"), "%"), note="CAN SLIM 'C': current quarterly growth")
    p.add("Latest quarter profit vs a year ago", hist.get("q_pat_yoy"), poor=-5, great=25, weight=1.2,
          display=fmt(hist.get("q_pat_yoy"), "%"))
    acc = None
    if hist.get("q_pat_yoy") is not None and hist.get("q_pat_yoy_prev") is not None:
        acc = hist["q_pat_yoy"] - hist["q_pat_yoy_prev"]
    p.add("Earnings acceleration", acc, poor=-15, great=15, weight=0.6,
          display=f"{acc:+.1f} pts" if acc is not None else "—", note="is quarterly profit growth speeding up?")
    fwd = g(b, "per_share", "earnings_growth_fwd")
    fwd = fwd * 100 if isinstance(fwd, (int, float)) and abs(fwd) < 5 else None
    p.add("Expected earnings growth (analysts)", fwd, poor=0, great=20, weight=0.8, display=fmt(fwd, "%"))
    return p.result()


def pillar_valuation(b, prof, fv: Dict[str, Any]) -> Dict[str, Any]:
    p = Pillar("valuation")
    v = b.get("valuation") or {}
    fin = b.get("is_financial")
    if fv.get("available"):
        disc = (1 - fv["price_to_fv"]) * 100
        p.add("Price vs Sentinel fair value", disc, poor=-40, great=30, weight=3,
              display=f"{abs(disc):.0f}% {'below' if disc >= 0 else 'above'} ₹{fv['value']:,.0f}",
              note=f"{fv['uncertainty'].lower()} uncertainty; needs {fv['margin_of_safety']}% discount to be a clear buy")
    pe = v.get("pe") if v.get("pe") and v.get("pe") > 0 else None
    p.add("P/E", pe, poor=prof["pe"][0], great=prof["pe"][1], weight=1.4, display=fmt(pe, "x"),
          peers=peer_vals(b, "pe", positive_only=True), higher_better=False)
    if fin:
        p.add("P/B", v.get("pb"), poor=prof["pb"][0], great=prof["pb"][1], weight=1.4, display=fmt(v.get("pb"), "x"),
              peers=peer_vals(b, "pb", positive_only=True), higher_better=False)
    else:
        ev = v.get("ev_ebitda") if v.get("ev_ebitda") and v.get("ev_ebitda") > 0 else None
        p.add("EV / EBITDA", ev, poor=prof["ev_ebitda"][0], great=prof["ev_ebitda"][1], weight=1.2,
              display=fmt(ev, "x"), peers=peer_vals(b, "ev_ebitda", positive_only=True), higher_better=False)
        fcfy = None
        fcf_ps, price = g(b, "per_share", "fcf_ps"), g(b, "price", "live")
        if fcf_ps is not None and price:
            fcfy = fcf_ps / price * 100
        p.add("Free cash flow yield", fcfy, poor=0, great=6, weight=0.8, display=fmt_plain_pct(fcfy))
    peg = None
    gr = g(b, "ratios", "revenue_cagr_3y") or g(b, "ratios", "eps_growth")
    if pe and gr and gr > 0:
        peg = pe / gr
    p.add("PEG (P/E ÷ growth)", peg, poor=3.0, great=0.8, weight=0.8, display=fmt(peg),
          higher_better=False, note="QGLP 'P': price judged against growth")
    p.add("Dividend yield", v.get("div_yield"), poor=0, great=3.5, weight=0.4, display=fmt_plain_pct(v.get("div_yield")),
          peers=peer_vals(b, "div_yield"))
    return p.result()


def pillar_health(b, prof) -> Dict[str, Any]:
    p = Pillar("health")
    r, f, t, fin = b.get("ratios") or {}, b.get("forensics") or {}, b.get("technicals") or {}, b.get("is_financial")
    if not fin:
        p.add("Debt / equity", r.get("debt_to_equity"), poor=prof["de"][0], great=prof["de"][1], weight=1.6,
              display=fmt(r.get("debt_to_equity")), peers=peer_vals(b, "de"), higher_better=False)
        p.add("Interest coverage", r.get("interest_coverage"), poor=prof["icr"][0], great=prof["icr"][1], weight=1.3,
              display=fmt(r.get("interest_coverage"), "x"))
        p.add("Current ratio", r.get("current_ratio"), poor=prof["cr"][0], great=prof["cr"][1], weight=0.7,
              display=fmt(r.get("current_ratio")))
        alt = f.get("altman") or {}
        p.add("Altman Z'' (distress risk)", alt.get("z") if alt.get("available") else None, poor=1.1, great=4.5,
              weight=1.4, display=f"{alt['z']} ({alt['zone']})" if alt.get("available") else "—",
              note=alt.get("note") or "below 1.1 = distress zone, above 2.6 = safe")
    p.add("Price volatility (annualised)", t.get("volatility_ann"), poor=50, great=16, weight=0.8,
          display=fmt_plain_pct(t.get("volatility_ann")), higher_better=False)
    p.add("Worst fall in the last year", t.get("max_drawdown_1y"), poor=-50, great=-12, weight=0.6,
          display=fmt_plain_pct(t.get("max_drawdown_1y")))
    ben = f.get("beneish") or {}
    p.flag("Beneish M-score (manipulation screen)", (not ben["flag"]) if ben.get("available") else None, 85,
           f"{ben['m']} ({'flag' if ben['flag'] else 'clear'})" if ben.get("available") else "—",
           note=ben.get("note") or "above −1.78 suggests elevated risk of earnings manipulation", weight=0.8)
    return p.result()


def pillar_governance(b, prof) -> Dict[str, Any]:
    p = Pillar("governance")
    gov, esg, mgmt = b.get("governance") or {}, b.get("esg") or {}, b.get("management") or {}
    p.add("Promoter shares pledged", gov.get("pledge_pct"), poor=15, great=0, weight=2,
          display=fmt_plain_pct(gov.get("pledge_pct")), higher_better=False,
          note=gov.get("pledge_note") or "pledged shares can be sold by lenders in a fall")
    p.add("Promoter holding change (1 year)", gov.get("promoter_change_yoy"), poor=-5, great=1.5, weight=1.2,
          display=f"{gov['promoter_change_yoy']:+.2f} pts" if gov.get("promoter_change_yoy") is not None else "—")
    inst = institutions_change(b)
    p.add("Institutions (FII + DII) change, 1 year", inst, poor=-3, great=3, weight=1.2,
          display=f"{inst:+.2f} pts" if inst is not None else "—", note="CAN SLIM 'I': institutional sponsorship")
    p.add("ESG risk (Sustainalytics)", esg.get("risk_score"), poor=40, great=12, weight=0.8,
          display=fmt(esg.get("risk_score")), higher_better=False)
    p.add("Management quality (curated)", mgmt.get("mgmt_score"), poor=55, great=90, weight=0.8,
          display=f"{mgmt['mgmt_score']}/100" if mgmt.get("mgmt_score") is not None else "—")
    flags = g(mgmt, "qualitative", "governance_red_flags")
    p.flag("No governance red flags on file", (not flags) if mgmt.get("available") else None, 80,
           flags[0] if flags else "none", weight=0.8)
    return p.result()


def pillar_momentum(b) -> Dict[str, Any]:
    p = Pillar("momentum")
    t = b.get("technicals") or {}
    n = g(b, "macro", "nifty") or {}
    r12 = t.get("ret_1y")
    r1 = t.get("ret_1m")
    r12_1 = ((1 + r12 / 100) / (1 + r1 / 100) - 1) * 100 if r12 is not None and r1 is not None else None
    rel6 = (t["ret_6m"] - n["ret_6m"]) if t.get("ret_6m") is not None and n.get("ret_6m") is not None else None
    rel12 = (r12 - n["ret_1y"]) if r12 is not None and n.get("ret_1y") is not None else None
    p.add("12-month return excluding last month", r12_1, poor=-20, great=40, weight=1.4, display=fmt(r12_1, "%"),
          peers=None, note="the classic momentum factor (skips the last month's noise)")
    p.add("6-month return vs NIFTY", rel6, poor=-15, great=15, weight=1.4, display=fmt(rel6, "%"),
          note="relative strength, as in IBD's RS rating")
    p.add("1-year return vs NIFTY", rel12, poor=-20, great=25, weight=1, display=fmt(rel12, "%"),
          note="peers' 1-year returns are shown in the peer table")
    p.add("Distance from 52-week high", t.get("pct_from_high"), poor=-35, great=-2, weight=1.1,
          display=fmt(t.get("pct_from_high"), "%"), note="leaders trade near their highs")
    p.add("Price vs 200-day average", t.get("price_vs_sma200"), poor=-15, great=12, weight=1.2,
          display=fmt(t.get("price_vs_sma200"), "%"))
    rsi = t.get("rsi14")
    rsi_score = None if rsi is None else (lin(rsi, 30, 60) if rsi <= 68 else lin(rsi, 85, 68))
    p.metrics.append({"label": "RSI (14 days)", "value": rsi, "display": f"{rsi:.0f}" if rsi is not None else "—",
                      "score": round(rsi_score) if rsi_score is not None else None, "abs_score": round(rsi_score) if rsi_score is not None else None,
                      "weight": 0.6, "status": "scored" if rsi is not None else "untested",
                      "note": "best between 55 and 68; above 75 is stretched", "rule": "rises to 100 at 60-68, falls after"})
    trend = t.get("trend")
    p.flag("Short-term trend (20 > 50-day average)", None if trend is None else trend == "bullish", 75,
           {"bullish": "up", "bearish": "down", "neutral": "sideways"}.get(trend or "", "—"), weight=0.7)
    return p.result()


def pillar_revisions(b) -> Dict[str, Any]:
    p = Pillar("revisions")
    a, est, news = b.get("analyst") or {}, b.get("estimates") or {}, b.get("news") or {}
    rev = (est.get("eps_revisions") or {})
    up = down = 0.0
    seen = False
    for per in ("0y", "+1y"):
        row = rev.get(per) or {}
        if row.get("upLast30days") is not None or row.get("downLast30days") is not None:
            seen = True
            up += row.get("upLast30days") or 0
            down += row.get("downLast30days") or 0
    net_rev = (up - down) / max(1.0, up + down) * 100 if seen and (up + down) > 0 else (0.0 if seen else None)
    p.add("Analysts raising vs cutting EPS (30 days)", net_rev, poor=-60, great=60, weight=1.6,
          display=f"{int(up)} up · {int(down)} down" if seen else "—", note="Zacks: revisions lead prices")
    trend = (est.get("eps_trend") or {}).get("0y") or (est.get("eps_trend") or {}).get("+1y") or {}
    chg = None
    if trend.get("current") and trend.get("90daysAgo"):
        chg = (trend["current"] / trend["90daysAgo"] - 1) * 100
    p.add("Change in consensus EPS (90 days)", chg, poor=-8, great=8, weight=1.4, display=fmt(chg, "%"))
    p.add("Upside to analyst mean target", a.get("upside_pct"), poor=-10, great=25, weight=1,
          display=fmt(a.get("upside_pct"), "%"))
    p.add("Analysts with Buy ratings", a.get("buy_pct"), poor=30, great=90, weight=0.8,
          display=fmt_plain_pct(a.get("buy_pct")))
    tot = news.get("total") or 0
    tone = ((news.get("positive", 0) - news.get("negative", 0)) / tot * 100) if tot else None
    p.add("News tone (recent headlines)", tone, poor=-50, great=50, weight=0.5,
          display=f"{news.get('positive', 0)} positive · {news.get('negative', 0)} negative" if tot else "—")
    return p.result()


def pillar_macro(b) -> Dict[str, Any]:
    p = Pillar("macro")
    m = b.get("macro") or {}
    reg = m.get("regime") or {}
    p.add("Market direction (NIFTY)", {1: 85, 0: 50, -1: 15}.get(reg.get("tilt")) if reg.get("state") not in (None, "unknown") else None,
          poor=0, great=100, weight=1.3, display=reg.get("label") or "—", note=reg.get("note") or "")
    sec = m.get("sector") or {}
    if sec:
        pct = (sec["of"] - sec["rank"]) / max(1, sec["of"] - 1) * 100
        p.add("Sector strength rank", pct, poor=0, great=100, weight=1.4,
              display=f"#{sec['rank']} of {sec['of']} · {sec['name']}", note="NSE sector indices ranked by 3- and 6-month return vs NIFTY")
        p.add("Sector 3-month return vs NIFTY", sec.get("rel_3m"), poor=-8, great=8, weight=0.8, display=fmt(sec.get("rel_3m"), "%"))
    else:
        p.add("Sector strength rank", None, poor=0, great=100, weight=1.4, note="no sector index mapped")
    impacts = m.get("impacts") or []
    if m.get("available"):
        net = sum(i["effect"] for i in impacts)
        p.add("Macro factors for this sector", net, poor=-2, great=2, weight=1,
              display=("neutral" if net == 0 else f"{'tailwind' if net > 0 else 'headwind'} ({net:+d})"),
              note="; ".join(f"{i['text']} ({i['evidence']})" for i in impacts if i["effect"]) or "no active factor touches this sector")
    vix = m.get("vix") or {}
    p.add("India VIX (fear gauge)", vix.get("last"), poor=26, great=12, weight=0.5, display=fmt(vix.get("last")),
          higher_better=False)
    return p.result()


# ---------------------------------------------------------------------------
# the decision
# ---------------------------------------------------------------------------
def weighted(pillars: Dict[str, Dict[str, Any]], weights: Dict[str, float]) -> Tuple[Optional[int], float]:
    got = [(pillars[k]["score"], w * pillars[k]["coverage"]) for k, w in weights.items() if pillars[k]["score"] is not None]
    if not got:
        return None, 0.0
    wsum = sum(w for _, w in got)
    cov = sum(w for _, w in got) / sum(weights.values())
    return round(sum(s * w for s, w in got) / wsum), round(cov, 2)


def style_of(q: Optional[int], v: Optional[int], m: Optional[int]) -> Dict[str, str]:
    """Trendlyne-style combination of Quality, Valuation and Momentum (G good, M middle, B bad)."""
    def gb(x, hi=60, lo=45):
        return "?" if x is None else "G" if x >= hi else "B" if x < lo else "M"
    code = gb(q) + gb(v) + gb(m)
    labels = {
        "GGG": "Quality business at a fair price, and the market agrees",
        "GGB": "Quality at a fair price, currently out of favour",
        "GBG": "Quality business, priced richly, in favour",
        "GBB": "Quality business, but expensive and losing momentum",
        "BGG": "Turnaround candidate: cheap and gaining momentum",
        "BGB": "Cheap for a reason: possible value trap",
        "BBG": "Momentum without fundamentals: speculative",
        "BBB": "Weak, expensive and falling",
    }
    if "?" in code:
        return {"code": code, "label": "Mixed picture", "dimensions": "Quality · Valuation · Momentum"}
    # a middle reading leans to whichever side it is closer to
    lean = "".join(c if c != "M" else ("G" if x >= 52.5 else "B") for c, x in zip(code, (q, v, m)))
    return {"code": code, "label": labels[lean], "dimensions": "Quality · Valuation · Momentum"}


def red_flags(b: Dict[str, Any]) -> List[Dict[str, str]]:
    out = []
    gov, f = b.get("governance") or {}, b.get("forensics") or {}
    pledge = gov.get("pledge_pct")
    if pledge is not None and pledge > 15:
        out.append({"level": "hard", "text": f"{pledge:.1f}% of promoter shares are pledged (above 15%)"})
    chg = gov.get("promoter_change_yoy")
    if chg is not None and chg <= -5:
        out.append({"level": "hard", "text": f"Promoters cut their stake by {abs(chg):.1f} points in a year"})
    alt = f.get("altman") or {}
    if alt.get("available") and alt["zone"] == "distress":
        r0 = b.get("ratios") or {}
        icr, de = r0.get("interest_coverage"), r0.get("debt_to_equity")
        stretched = (icr is not None and icr < 2.5) or (de is not None and de > 1.5)
        out.append({"level": "hard" if stretched else "soft",
                    "text": f"Altman Z'' of {alt['z']} is in the distress zone"
                            + ("" if stretched else ", though interest cover and leverage look manageable")})
    pio = f.get("piotroski") or {}
    if pio.get("available") and pio["score"] <= 2:
        out.append({"level": "soft", "text": f"Piotroski F-score {pio['score']}/9: financials deteriorating"})
    ben = f.get("beneish") or {}
    if ben.get("available") and ben["flag"]:
        out.append({"level": "soft", "text": f"Beneish M-score {ben['m']} is above −1.78 (earnings-quality warning)"})
    flags = g(b, "management", "qualitative", "governance_red_flags")
    if flags:
        out.append({"level": "soft", "text": f"Governance watchpoint: {flags[0]}"})
    r = b.get("ratios") or {}
    if not b.get("is_financial") and r.get("interest_coverage") is not None and 0 <= r["interest_coverage"] < 1.5:
        out.append({"level": "soft", "text": f"Operating profit covers interest only {r['interest_coverage']:.1f}x"})
    return out


def decide(b: Dict[str, Any], pillars: Dict[str, Dict[str, Any]], fv: Dict[str, Any]) -> Dict[str, Any]:
    lt, lt_cov = weighted(pillars, LT_WEIGHTS)
    st, st_cov = weighted(pillars, ST_WEIGHTS)
    if lt is None and st is None:
        overall = None
    elif lt is None or st is None:
        overall = lt if st is None else st
    else:
        overall = round(BLEND["long_term"] * lt + BLEND["short_term"] * st)
    q = pillars["quality"]["score"]
    val = pillars["valuation"]["score"]
    mom = pillars["momentum"]["score"]
    regime = g(b, "macro", "regime", "state")
    flags = red_flags(b)
    hard = [f for f in flags if f["level"] == "hard"]
    coverage = round((lt_cov * BLEND["long_term"] + st_cov * BLEND["short_term"]), 2)
    price = g(b, "price", "live")

    buy_bar = 63 + (4 if regime == "correction" else 0)
    tests = [
        ("Red-flag gate", f"{len(hard)} hard flag(s)" if hard else "no hard flags", not hard),
        (f"Sentinel score ≥ {buy_bar}", f"{overall}", overall is not None and overall >= buy_bar),
        ("Long-term score ≥ 60", f"{lt}", lt is not None and lt >= 60),
        ("Quality ≥ 50", f"{q}", q is not None and q >= 50),
        ("Valuation ≥ 40 or price below buy-below", f"{val}" + (f" · price ₹{price:,.0f} vs buy-below ₹{fv['buy_below']:,.0f}" if fv.get("available") and price else ""),
         (val is not None and val >= 40) or (fv.get("available") and price and price <= fv["buy_below"])),
        ("Not a falling knife (momentum ≥ 35)", f"{mom}", mom is None or mom >= 35),
    ]
    all_buy = all(t[2] for t in tests)
    # a low score alone is not a sell if the price is still rising: the backtest showed
    # weak-but-rising stocks kept outperforming
    sell = (overall is not None and overall <= 40 and (mom is None or mom < 45)) \
        or (lt is not None and st is not None and lt < 45 and st < 40) \
        or (bool(hard) and (overall or 0) < 55)

    what = []
    if all_buy:
        verdict = "BUY"
    elif sell:
        verdict = "SELL"
    else:
        verdict = "WATCH"
        if hard:
            what.append(f"Clears only if this is resolved: {hard[0]['text'].lower()}")
        if q is not None and q >= 55 and val is not None and val < 40 and fv.get("available"):
            what.append(f"Good business, but the price is ahead of value: a buy below ₹{fv['buy_below']:,.0f}")
        if lt is not None and lt >= 60 and mom is not None and mom < 35:
            sma = g(b, "technicals", "sma200")
            what.append("Fundamentals pass; wait for the trend to turn" + (f" (back above the 200-day average, ₹{sma:,.0f})" if sma else ""))
        if st is not None and st >= 60 and lt is not None and lt < 55:
            what.append("The price is strong but the business case is not: a trade at best, not an investment")
        if not what:
            plain = {
                0: "a red flag needs to clear",
                1: f"the overall score is {overall} (a buy needs {buy_bar})",
                2: f"the long-term score is {lt} (a buy needs 60)",
                3: f"quality scores {q} (a buy needs 50)",
                4: f"valuation scores {val} and the price is above the buy-below level",
                5: f"momentum is weak at {mom}, so the price is still falling",
            }
            failing = [plain[i] for i, t in enumerate(tests) if not t[2]]
            what.append("Not a buy yet: " + " and ".join(failing[:2]) if failing else "Close to a decision either way")

    # conviction 1-10: distance from the thresholds, agreement between pillars, data coverage
    core = [pillars[k]["score"] for k in ("quality", "growth", "valuation", "health", "momentum") if pillars[k]["score"] is not None]
    spread = statistics.pstdev(core) if len(core) > 2 else 25
    if verdict == "BUY":
        margin = (overall or 0) - buy_bar
    elif verdict == "SELL":
        margin = 40 - (overall or 40) + (8 if hard else 0)
    else:
        margin = 6 - min(abs((overall or 52) - 52), 12) / 2
    conv = 5 + margin / 4 - (spread - 15) / 10 - (1 - coverage) * 4
    conv = int(max(1, min(10, round(conv))))
    level = "High" if conv >= 8 else "Medium" if conv >= 5 else "Low"

    style = style_of(q, val, mom)
    lt_v = "BUY" if lt is not None and lt >= 62 else "SELL" if lt is not None and lt < 42 else "WATCH"
    st_v = "BUY" if st is not None and st >= 62 else "SELL" if st is not None and st < 40 else "WATCH"

    strengths = [(pillars[k]["name"], pillars[k]["score"]) for k in pillars if pillars[k]["score"] is not None]
    strengths.sort(key=lambda x: -x[1])
    best, worst = strengths[:2], strengths[-2:]

    if verdict == "BUY":
        headline = f"{style['label']}."
        rationale = (f"Scores {overall}/100 with every buy test passed. Strongest on {best[0][0].lower()} ({best[0][1]})"
                     + (f" and {best[1][0].lower()} ({best[1][1]})" if len(best) > 1 else "") + ".")
    elif verdict == "SELL":
        headline = hard[0]["text"] + "." if hard else f"{style['label']}."
        rationale = (f"Scores {overall}/100. Weakest on {worst[-1][0].lower()} ({worst[-1][1]})"
                     + (f" and {worst[0][0].lower()} ({worst[0][1]})" if len(worst) > 1 else "") + ".")
    else:
        headline = what[0] + "."
        rationale = f"Scores {overall}/100: {style['label'].lower()}."
    if fv.get("available"):
        rationale += f" Fair value ₹{fv['value']:,.0f} ({fv['band'].lower()}, {fv['uncertainty'].lower()} uncertainty)."

    return {
        "verdict": verdict, "conviction": level, "confidence": conv,
        "headline": headline, "rationale": rationale, "what_would_change": what,
        "scores": {"overall": overall, "long_term": lt, "short_term": st, "coverage": coverage,
                   "grade": grade(overall)},
        "horizons": {"long_term": {"verdict": lt_v, "score": lt, "label": "Long term (2-5 years)",
                                   "weights": LT_WEIGHTS},
                     "short_term": {"verdict": st_v, "score": st, "label": "Short term (1-3 months)",
                                    "weights": ST_WEIGHTS}},
        "style": style, "red_flags": flags,
        "decision_path": [{"test": t[0], "detail": t[1], "passed": bool(t[2])} for t in tests],
        "sell_rules": ["Sentinel score ≤ 40 with momentum below 45", "long-term < 45 and short-term < 40",
                       "a hard red flag with a score under 55"],
        "buy_bar": buy_bar, "data_coverage": coverage,
    }


def evaluate(b: Dict[str, Any]) -> Dict[str, Any]:
    kind, prof = profile_for(b)
    pillars: Dict[str, Dict[str, Any]] = {}
    pillars["quality"] = pillar_quality(b, prof)
    fv = fair_value(b, pillars["quality"]["score"])
    pillars["growth"] = pillar_growth(b, prof)
    pillars["valuation"] = pillar_valuation(b, prof, fv)
    pillars["health"] = pillar_health(b, prof)
    pillars["governance"] = pillar_governance(b, prof)
    pillars["momentum"] = pillar_momentum(b)
    pillars["revisions"] = pillar_revisions(b)
    pillars["macro"] = pillar_macro(b)
    for k, pl in pillars.items():
        pl["grade"] = grade(pl["score"])
        pl["horizon"] = "long" if k in LT_WEIGHTS else "short"
        pl["weight"] = LT_WEIGHTS.get(k) or ST_WEIGHTS.get(k)
    d = decide(b, pillars, fv)
    return {
        "engine": ENGINE, "profile": kind, "pillars": pillars, "fair_value": fv, "decision": d,
        "forensics": b.get("forensics") or {}, "macro": b.get("macro") or {},
        "methodology": {"sources": SOURCES, "lt_weights": LT_WEIGHTS, "st_weights": ST_WEIGHTS, "blend": BLEND,
                        "assumptions": {"risk_free": RISK_FREE, "equity_risk_premium": EQUITY_RISK_PREMIUM}},
        # fields the audit log, portfolio and history pages read
        "verdict": {
            "verdict": d["verdict"], "confidence": d["confidence"], "winner": d["style"]["label"],
            "rationale": d["rationale"], "key_catalyst": d["headline"],
            "bull_score": d["scores"]["long_term"], "bear_score": d["scores"]["short_term"],
            "net": d["scores"]["overall"], "composite": d["scores"]["overall"], "engine": ENGINE,
            "gate": {"status": "tripped" if any(f["level"] == "hard" for f in d["red_flags"]) else "passed",
                     "reasons": [f["text"] for f in d["red_flags"]]},
            "data_coverage": d["data_coverage"],
        },
        "scores": {k: {"score": v["score"]} for k, v in pillars.items()},
    }
