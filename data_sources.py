"""Alpha Sentinel - evidence assembly.

Turns raw Yahoo Finance / NSE data into the structured bundle the dashboard
and the scoring engine use. Rules followed throughout:

* No invented numbers. A value Yahoo does not supply stays None and is
  listed in ``data_gaps``; the scoring engine skips rules it cannot test.
* Scoring always uses DAILY bars and only COMPLETED sessions for volume,
  whatever chart timeframe the user is viewing.
* Peer and sector comparisons use live peer data (median of real peers),
  not hard-coded benchmarks.
"""
from __future__ import annotations

import logging
import math
import re
import statistics
from typing import Any, Callable, Dict, List, Optional, Tuple

import market_data as md
from market_data import safe_float
from nse_universe import NSE_UNIVERSE, lookup_stock, same_sector, search_local
import nse_data
import forensics
import macro
from engines.esg import get_esg_and_management_bundle

logger = logging.getLogger("alpha_sentinel.data")

CR = 1e7  # one crore


class SymbolNotFound(Exception):
    pass


# ---------------------------------------------------------------------------
# Formatting
# ---------------------------------------------------------------------------
def fmt_inr(val: Optional[float], currency: str = "INR") -> str:
    """Indian-style money: ₹1.23L Cr / ₹9,640 Cr / ₹12.5 Cr."""
    if val is None:
        return "—"
    if currency and currency != "INR":
        m = val / 1e6
        return f"{currency} {m:,.0f}M" if abs(m) >= 1 else f"{currency} {val:,.0f}"
    sign = "-" if val < 0 else ""
    cr = abs(val) / CR
    if cr >= 100000:
        return f"{sign}₹{cr / 100000:.2f}L Cr"
    if cr >= 1000:
        return f"{sign}₹{cr:,.0f} Cr"
    if cr >= 1:
        return f"{sign}₹{cr:,.1f} Cr"
    return f"{sign}₹{abs(val):,.0f}"


def _round(v: Optional[float], n: int = 2) -> Optional[float]:
    return None if v is None else round(v, n)


def _pct(a: Optional[float], b: Optional[float]) -> Optional[float]:
    """Percent change from b to a; None when b is missing or zero."""
    if a is None or b is None or b == 0:
        return None
    return round((a - b) / abs(b) * 100, 2)


def _ratio(a: Optional[float], b: Optional[float], scale: float = 1.0) -> Optional[float]:
    if a is None or b is None or b == 0:
        return None
    return a / b * scale


# ---------------------------------------------------------------------------
# Technical indicators (daily bars)
# ---------------------------------------------------------------------------
def sma(values: List[float], n: int) -> List[Optional[float]]:
    out: List[Optional[float]] = []
    s = 0.0
    for i, v in enumerate(values):
        s += v
        if i >= n:
            s -= values[i - n]
        out.append(s / n if i >= n - 1 else None)
    return out


def rsi_wilder(closes: List[float], n: int = 14) -> List[Optional[float]]:
    """Wilder's RSI (the standard definition used by charting platforms)."""
    out: List[Optional[float]] = [None] * len(closes)
    if len(closes) <= n:
        return out
    gains = losses = 0.0
    for i in range(1, n + 1):
        d = closes[i] - closes[i - 1]
        gains += max(d, 0)
        losses += max(-d, 0)
    ag, al = gains / n, losses / n
    out[n] = 100.0 if al == 0 else 100 - 100 / (1 + ag / al)
    for i in range(n + 1, len(closes)):
        d = closes[i] - closes[i - 1]
        ag = (ag * (n - 1) + max(d, 0)) / n
        al = (al * (n - 1) + max(-d, 0)) / n
        out[i] = 100.0 if al == 0 else 100 - 100 / (1 + ag / al)
    return out


def compute_technicals(daily: List[Dict[str, Any]], session_open: bool) -> Dict[str, Any]:
    """Indicators from daily OHLCV. ``session_open`` excludes today's partial bar from RVOL."""
    if len(daily) < 2:
        return {"available": False}
    closes = [b["close"] for b in daily]
    vols = [b["volume"] for b in daily]
    s20, s50, s200 = sma(closes, 20), sma(closes, 50), sma(closes, 200)
    rsi = rsi_wilder(closes)
    last = closes[-1]

    # Completed-session relative volume: last full day vs the 20 days before it.
    vol_idx = len(vols) - 2 if session_open and len(vols) >= 2 else len(vols) - 1
    prior = [v for v in vols[max(0, vol_idx - 20):vol_idx] if v > 0]
    rvol = round(vols[vol_idx] / statistics.mean(prior), 2) if prior and vols[vol_idx] > 0 else None

    def last_val(series):
        return next((v for v in reversed(series) if v is not None), None)

    sma20, sma50, sma200 = s20[-1], s50[-1], s200[-1]
    if sma20 is not None and sma50 is not None:
        if last > sma20 > sma50:
            trend = "bullish"
        elif last < sma20 < sma50:
            trend = "bearish"
        else:
            trend = "neutral"
    else:
        trend = None

    window = daily[-252:]
    hi = max(b["high"] for b in window)
    lo = min(b["low"] for b in window)
    pos = round((last - lo) / (hi - lo) * 100, 1) if hi > lo else None

    def ret(days):
        return _pct(last, closes[-1 - days]) if len(closes) > days else None

    # annualised volatility of daily returns over the last 60 sessions
    rets = [math.log(closes[i] / closes[i - 1]) for i in range(max(1, len(closes) - 60), len(closes)) if closes[i - 1] > 0]
    vol_ann = round(statistics.pstdev(rets) * math.sqrt(252) * 100, 1) if len(rets) > 10 else None

    # max drawdown over the window
    peak, mdd = window[0]["close"], 0.0
    for b in window:
        peak = max(peak, b["close"])
        mdd = min(mdd, (b["close"] - peak) / peak * 100)

    lb = daily[-1]
    day_pos = round((lb["close"] - lb["low"]) / (lb["high"] - lb["low"]) * 100, 1) if lb["high"] > lb["low"] else None

    return {
        "available": True,
        "trend": trend,
        "rsi14": _round(last_val(rsi), 1),
        "rvol": rvol,
        "rvol_basis": "last completed session vs prior 20" ,
        "sma20": _round(sma20), "sma50": _round(sma50), "sma200": _round(sma200),
        "price_vs_sma20": _pct(last, sma20), "price_vs_sma50": _pct(last, sma50), "price_vs_sma200": _pct(last, sma200),
        "high_52w": _round(hi), "low_52w": _round(lo), "pos_52w": pos, "pct_from_high": _pct(last, hi),
        "ret_1m": ret(21), "ret_3m": ret(63), "ret_6m": ret(126), "ret_1y": ret(250),
        "volatility_ann": vol_ann, "max_drawdown_1y": round(mdd, 1),
        "day_range_pos": day_pos,
        "bars": len(daily),
    }


def chart_series(bars: List[Dict[str, Any]]) -> Dict[str, Any]:
    """OHLC plus SMA20/SMA50/RSI per bar, aligned to the chart's own timeframe."""
    closes = [b["close"] for b in bars]
    s20, s50, rsi = sma(closes, 20), sma(closes, 50), rsi_wilder(closes)
    out = []
    for i, b in enumerate(bars):
        out.append({**b, "sma20": _round(s20[i]), "sma50": _round(s50[i]), "rsi": _round(rsi[i], 1)})
    return {"ohlc": out}


# ---------------------------------------------------------------------------
# Financial statements
# ---------------------------------------------------------------------------
STATEMENT_LAYOUT: Dict[str, List[Tuple[str, List[str], str]]] = {
    # (label, yahoo keys in priority order, kind) kind: money | eps | pct
    "income": [
        ("Revenue", ["TotalRevenue", "OperatingRevenue"], "money"),
        ("Net Interest Income", ["NetInterestIncome"], "money"),
        ("Gross Profit", ["GrossProfit"], "money"),
        ("EBITDA", ["EBITDA", "NormalizedEBITDA"], "money"),
        ("EBIT", ["EBIT", "OperatingIncome"], "money"),
        ("Interest Expense", ["InterestExpense"], "money"),
        ("Profit Before Tax", ["PretaxIncome"], "money"),
        ("Tax", ["TaxProvision"], "money"),
        ("Net Profit (PAT)", ["NetIncomeCommonStockholders", "NetIncome"], "money"),
        ("EPS (Diluted, ₹)", ["DilutedEPS", "BasicEPS"], "eps"),
    ],
    "balance": [
        ("Total Assets", ["TotalAssets"], "money"),
        ("Current Assets", ["CurrentAssets"], "money"),
        ("Cash & Equivalents", ["CashAndCashEquivalents", "CashCashEquivalentsAndShortTermInvestments"], "money"),
        ("Inventory", ["Inventory"], "money"),
        ("Receivables", ["AccountsReceivable", "Receivables"], "money"),
        ("Net PP&E", ["NetPPE"], "money"),
        ("Total Liabilities", ["TotalLiabilitiesNetMinorityInterest"], "money"),
        ("Current Liabilities", ["CurrentLiabilities"], "money"),
        ("Total Debt", ["TotalDebt"], "money"),
        ("Net Debt", ["NetDebt"], "money"),
        ("Shareholders' Equity", ["StockholdersEquity", "CommonStockEquity"], "money"),
        ("Working Capital", ["WorkingCapital"], "money"),
    ],
    "cashflow": [
        ("Cash from Operations", ["OperatingCashFlow", "CashFlowFromContinuingOperatingActivities"], "money"),
        ("Capital Expenditure", ["CapitalExpenditure"], "money"),
        ("Free Cash Flow", ["FreeCashFlow"], "money"),
        ("Cash from Investing", ["InvestingCashFlow"], "money"),
        ("Cash from Financing", ["FinancingCashFlow"], "money"),
        ("Dividends Paid", ["CashDividendsPaid", "CommonStockDividendPaid"], "money"),
        ("Share Buybacks", ["RepurchaseOfCapitalStock"], "money"),
        ("Debt Issued", ["IssuanceOfDebt"], "money"),
        ("Debt Repaid", ["RepaymentOfDebt"], "money"),
        ("Closing Cash", ["EndCashPosition"], "money"),
    ],
}

_CAMEL = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")


def humanize(key: str) -> str:
    return _CAMEL.sub(" ", key).replace("E B I T D A", "EBITDA")


def _pick(items: Dict[str, List[Optional[float]]], keys: List[str]) -> Optional[List[Optional[float]]]:
    for k in keys:
        if k in items:
            return items[k]
    return None


def _period_label(date: str, quarterly: bool) -> str:
    """2025-03-31 -> FY25 (Indian fiscal year ends March) or Mar-25."""
    try:
        y, m = int(date[:4]), int(date[5:7])
    except (ValueError, TypeError):
        return str(date)
    if quarterly:
        mon = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][m - 1]
        return f"{mon}-{str(y)[2:]}"
    return f"FY{str(y)[2:]}"  # Indian FY is named by the year it ends in (Mar-25 -> FY25)


def build_statement(raw: Dict[str, Any], kind: str, quarterly: bool, currency: str) -> Dict[str, Any]:
    if not raw or not raw.get("periods"):
        return {"available": False, "periods": [], "rows": [], "other_rows": []}
    periods = raw["periods"]
    items = raw["items"]
    used = set()
    rows = []
    for label, keys, vkind in STATEMENT_LAYOUT[kind]:
        vals = None
        for k in keys:
            if k in items:
                vals = items[k]
                used.add(k)
                break
        if vals is None:
            continue
        rows.append(_row(label, vals, vkind, currency, quarterly))
    other = []
    for k, vals in items.items():
        if k in used:
            continue
        other.append(_row(humanize(k), vals, "eps" if "EPS" in k else ("count" if "Shares" in k or "Number" in k else "money"), currency, quarterly))
    return {
        "available": True,
        "periods": [_period_label(p, quarterly) for p in periods],
        "period_dates": periods,
        "rows": rows,
        "other_rows": other,
        "currency": currency,
    }


def _row(label, vals, vkind, currency, quarterly):
    fmt = []
    for v in vals:
        if v is None:
            fmt.append("—")
        elif vkind == "eps":
            fmt.append(f"{v:,.2f}")
        elif vkind == "count":
            fmt.append(f"{v / 1e7:,.2f} Cr")
        else:
            fmt.append(fmt_inr(v, currency))
    # growth vs previous period (annual) or same quarter last year (quarterly)
    lag = 4 if quarterly else 1
    growth = _pct(vals[0], vals[lag]) if len(vals) > lag and vals[0] is not None else None
    if growth is not None and vals[lag] is not None and vals[lag] < 0:
        growth = None  # growth off a negative base is meaningless
    return {"label": label, "values": vals, "display": fmt, "growth": growth,
            "growth_basis": "YoY (same quarter)" if quarterly else "YoY", "kind": vkind}


def derive_ratios(stmts: Dict[str, Any], info: Dict[str, Any]) -> Dict[str, Any]:
    """Ratios computed from the latest annual statements (with Yahoo info as backup)."""
    inc = (stmts.get("income_annual") or {}).get("items", {})
    bal = (stmts.get("balance_annual") or {}).get("items", {})
    cf = (stmts.get("cashflow_annual") or {}).get("items", {})

    def latest(items, keys, i=0):
        vals = _pick(items, keys)
        return vals[i] if vals and len(vals) > i else None

    rev = latest(inc, ["TotalRevenue", "OperatingRevenue"])
    rev_prev = latest(inc, ["TotalRevenue", "OperatingRevenue"], 1)
    rev_3y = latest(inc, ["TotalRevenue", "OperatingRevenue"], 3)
    ebitda = latest(inc, ["EBITDA", "NormalizedEBITDA"])
    ebit = latest(inc, ["EBIT", "OperatingIncome"])
    pat = latest(inc, ["NetIncomeCommonStockholders", "NetIncome"])
    pat_prev = latest(inc, ["NetIncomeCommonStockholders", "NetIncome"], 1)
    eps = latest(inc, ["DilutedEPS", "BasicEPS"])
    eps_prev = latest(inc, ["DilutedEPS", "BasicEPS"], 1)
    interest = latest(inc, ["InterestExpense"])
    assets = latest(bal, ["TotalAssets"])
    cur_liab = latest(bal, ["CurrentLiabilities"])
    cur_assets = latest(bal, ["CurrentAssets"])
    equity = latest(bal, ["StockholdersEquity", "CommonStockEquity"])
    equity_prev = latest(bal, ["StockholdersEquity", "CommonStockEquity"], 1)
    debt = latest(bal, ["TotalDebt"])
    cfo = latest(cf, ["OperatingCashFlow", "CashFlowFromContinuingOperatingActivities"])
    fcf = latest(cf, ["FreeCashFlow"])

    avg_eq = (equity + equity_prev) / 2 if equity is not None and equity_prev is not None else equity
    cap_employed = (assets - cur_liab) if assets is not None and cur_liab is not None else None

    roe = _ratio(pat, avg_eq, 100)
    if roe is None and safe_float(info.get("returnOnEquity")) is not None:
        roe = safe_float(info.get("returnOnEquity")) * 100

    def cagr(a, b, years):
        if a is None or b is None or a <= 0 or b <= 0:
            return None
        return round(((a / b) ** (1 / years) - 1) * 100, 2)

    out = {
        "revenue_growth": _pct(rev, rev_prev) if rev_prev and rev_prev > 0 else None,
        "revenue_cagr_3y": cagr(rev, rev_3y, 3),
        "pat_growth": _pct(pat, pat_prev) if pat_prev and pat_prev > 0 else None,
        "eps_growth": _pct(eps, eps_prev) if eps_prev and eps_prev > 0 else None,
        "ebitda_margin": _ratio(ebitda, rev, 100),
        "net_margin": _ratio(pat, rev, 100),
        "roe": roe,
        "roce": _ratio(ebit, cap_employed, 100),
        "debt_to_equity": _ratio(debt, equity),
        "current_ratio": _ratio(cur_assets, cur_liab),
        "interest_coverage": _ratio(ebit, abs(interest) if interest else None),
        "cfo_to_pat": _ratio(cfo, pat),
        "fcf": fcf,
        "fcf_display": fmt_inr(fcf) if fcf is not None else "—",
    }
    return {k: (round(v, 2) if isinstance(v, float) else v) for k, v in out.items()}


# ---------------------------------------------------------------------------
# Peers
# ---------------------------------------------------------------------------
YAHOO_TO_UNIVERSE_SECTOR = {
    "Financial Services": "Financials", "Technology": "Technology", "Healthcare": "Healthcare",
    "Energy": "Energy", "Utilities": "Power", "Industrials": "Industrials",
    "Basic Materials": "Metals", "Consumer Cyclical": "Automobile", "Consumer Defensive": "FMCG",
    "Communication Services": "Telecom", "Real Estate": "Real Estate",
}

PEER_FIELDS = {
    "pe": "trailingPE", "pb": "priceToBook", "ev_ebitda": "enterpriseToEbitda",
    "roe": "returnOnEquity", "op_margin": "operatingMargins", "net_margin": "profitMargins",
    "rev_growth": "revenueGrowth", "earn_growth": "earningsGrowth", "de": "debtToEquity",
    "beta": "beta", "ret_1y": "52WeekChange",
}
PCT_FIELDS = {"roe", "op_margin", "net_margin", "rev_growth", "earn_growth", "ret_1y"}


def dividend_yield_pct(info: Dict[str, Any]) -> Optional[float]:
    """Dividend yield in percent. Yahoo's `dividendYield` is already a percent
    (0.44 = 0.44%); `trailingAnnualDividendYield` is a fraction and is sometimes
    0 for NSE names that do pay, so it is only the fallback."""
    dy = safe_float(info.get("dividendYield"))
    if dy is not None and 0 < dy < 25:
        return round(dy, 2)
    tr = safe_float(info.get("trailingAnnualDividendYield"))
    if tr is not None and 0 < tr < 0.25:
        return round(tr * 100, 2)
    rate, px = safe_float(info.get("dividendRate")), safe_float(info.get("currentPrice") or info.get("regularMarketPrice"))
    if rate and px and rate > 0:
        return round(rate / px * 100, 2)
    if dy is not None or tr is not None:
        return 0.0
    return None


def peer_snapshot(symbol: str) -> Optional[Dict[str, Any]]:
    """Comparable metrics for one company from Yahoo info (cached 6 h)."""
    yf_sym = md.normalize_symbol(symbol)

    def _f():
        info = md.get_info(yf_sym)
        if not info:
            return None
        snap = {
            "symbol": md.display_symbol(yf_sym),
            "name": info.get("shortName") or info.get("longName") or symbol,
            "industry": info.get("industry"),
            "sector": info.get("sector"),
            "price": safe_float(info.get("currentPrice") or info.get("regularMarketPrice")),
            "market_cap": safe_float(info.get("marketCap")),
        }
        for k, src in PEER_FIELDS.items():
            v = safe_float(info.get(src))
            if v is not None and k in PCT_FIELDS:
                v = v * 100
            if v is not None and k == "de":
                v = v / 100  # Yahoo reports D/E in percent
            snap[k] = _round(v, 2)
        snap["div_yield"] = dividend_yield_pct(info)
        return snap
    return md.cached(f"peer2:{yf_sym}", "statements", _f, persist=True)


def find_peers(symbol: str, info: Dict[str, Any], limit: int = 6, extra: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    """Same-sector universe stocks, ranked by same Yahoo industry then market-cap closeness."""
    me = lookup_stock(symbol)
    sector = me["sector"] if me else YAHOO_TO_UNIVERSE_SECTOR.get(info.get("sector") or "", None)
    candidates = [s["symbol"] for s in (same_sector(symbol) if me else
                  [u for u in NSE_UNIVERSE if u["sector"] == sector])]
    candidates = [c for c in candidates if c != symbol][:10]
    if extra:
        candidates = list(dict.fromkeys([e.upper() for e in extra] + candidates))
    snaps = md.parallel({c: (lambda c=c: peer_snapshot(c)) for c in candidates}, timeout=20)
    peers = [s for s in snaps.values() if s and s.get("market_cap")]
    my_ind = info.get("industry")
    my_cap = safe_float(info.get("marketCap")) or 0

    def rank(p):
        forced = 0 if extra and p["symbol"] in [e.upper() for e in extra] else 1
        same_ind = 0 if my_ind and p.get("industry") == my_ind else 1
        dist = abs(math.log((p["market_cap"] or 1) / my_cap)) if my_cap else 0
        return (forced, same_ind, dist)

    peers.sort(key=rank)
    return peers[: max(limit, len(extra or []))]


def peer_median(peers: List[Dict[str, Any]], key: str) -> Optional[float]:
    vals = [p[key] for p in peers if p.get(key) is not None]
    if key in ("pe", "ev_ebitda", "pb"):
        vals = [v for v in vals if v > 0]  # negative multiples are not meaningful in a median
    return round(statistics.median(vals), 2) if len(vals) >= 2 else None


def valuation_matrix(me: Dict[str, Any], peers: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    rows = []
    spec = [
        ("P/E (TTM)", "pe", "x", True), ("P/B", "pb", "x", True), ("EV/EBITDA", "ev_ebitda", "x", True),
        ("ROE", "roe", "%", False), ("Operating margin", "op_margin", "%", False),
        ("Revenue growth (YoY)", "rev_growth", "%", False), ("Debt / Equity", "de", "", True),
        ("Dividend yield", "div_yield", "%", False),
    ]
    for label, key, unit, lower_better in spec:
        mine, med = me.get(key), peer_median(peers, key)
        status = "No comparison"
        if mine is not None and med is not None and med != 0:
            diff = (mine - med) / abs(med) * 100
            if lower_better:
                status = "Cheaper than peers" if diff < -15 else ("Pricier than peers" if diff > 20 else "In line")
                if key == "de":
                    status = "Less leveraged" if diff < -15 else ("More leveraged" if diff > 20 else "In line")
            else:
                status = "Better than peers" if diff > 15 else ("Worse than peers" if diff < -15 else "In line")
            if key in ("pe", "ev_ebitda") and mine <= 0:
                status = "Loss-making"
        rows.append({"metric": label, "key": key, "unit": unit, "company": mine, "peer_median": med,
                     "status": status, "n_peers": len([p for p in peers if p.get(key) is not None])})
    return rows


# ---------------------------------------------------------------------------
# News tone (whole-word lexicon, both directions)
# ---------------------------------------------------------------------------
POS_WORDS = {
    "beat", "beats", "surge", "surges", "surged", "jump", "jumps", "jumped", "rally", "rallies", "gain", "gains",
    "gained", "rise", "rises", "rose", "record", "upgrade", "upgrades", "upgraded", "outperform", "growth",
    "profit", "profits", "strong", "bullish", "expands", "expansion", "wins", "win", "order", "orders",
    "approval", "approved", "dividend", "buyback", "soars", "soared", "higher", "boost", "boosts",
}
NEG_WORDS = {
    "miss", "misses", "missed", "fall", "falls", "fell", "drop", "drops", "dropped", "slump", "slumps", "plunge",
    "plunges", "decline", "declines", "declined", "loss", "losses", "downgrade", "downgrades", "downgraded",
    "probe", "fraud", "penalty", "fine", "fined", "raid", "default", "weak", "bearish", "cut", "cuts", "lower",
    "slowdown", "lawsuit", "ban", "resigns", "resignation", "pledge", "selloff", "warning", "concern", "concerns",
}
_WORD = re.compile(r"[a-z]+")


def headline_tone(text: str) -> Tuple[str, int]:
    words = _WORD.findall(text.lower())
    score = sum(1 for w in words if w in POS_WORDS) - sum(1 for w in words if w in NEG_WORDS)
    return ("positive" if score > 0 else "negative" if score < 0 else "neutral"), score


def build_news(items: List[Dict[str, Any]], symbol: str) -> Dict[str, Any]:
    out = []
    for n in items:
        tone, s = headline_tone(n["title"])
        out.append({**n, "sentiment": tone, "tone_score": s, "ticker": symbol})
    return {
        "total": len(out),
        "positive": sum(1 for n in out if n["sentiment"] == "positive"),
        "negative": sum(1 for n in out if n["sentiment"] == "negative"),
        "neutral": sum(1 for n in out if n["sentiment"] == "neutral"),
        "recent": out,
        "source": "Yahoo Finance news feed" if out else None,
        "method": "whole-word finance lexicon (positive minus negative words per headline)",
    }


# ---------------------------------------------------------------------------
# Market-cap segment (approximate AMFI cut-offs)
# ---------------------------------------------------------------------------
def cap_segment(mcap: Optional[float]) -> Optional[str]:
    if mcap is None:
        return None
    cr = mcap / CR
    if cr >= 100000:
        return "Large"
    if cr >= 30000:
        return "Mid"
    return "Small"


# ---------------------------------------------------------------------------
# Main bundle
# ---------------------------------------------------------------------------
def fetch_complete_stock_data(raw_symbol: str, timeframe: str = "1y") -> Dict[str, Any]:
    yf_sym = md.normalize_symbol(raw_symbol)
    sym = md.display_symbol(yf_sym)
    nse_sym = yf_sym[:-3] if yf_sym.endswith((".NS", ".BO")) else sym

    base = md.parallel({
        "info": lambda: md.get_info(yf_sym),
        "quote": lambda: md.get_quote(yf_sym),
        "daily": lambda: md.get_history(yf_sym, "2y"),
        "chart": lambda: md.get_history(yf_sym, timeframe) if timeframe != "2y" else None,
        "stmts": lambda: md.get_statements(yf_sym),
        "news": lambda: md.get_news(yf_sym),
        "analyst": lambda: md.get_analyst(yf_sym),
        "holders": lambda: md.get_holders(yf_sym),
        "esg_y": lambda: md.get_sustainability(yf_sym),
        "gov": lambda: nse_data.get_governance(nse_sym) if yf_sym.endswith(".NS") else None,
        "macro": macro.snapshot,
    }, timeout=30)

    info = base["info"] or {}
    quote = base["quote"] or {}
    daily = base["daily"] or []
    if not quote.get("price") and not daily:
        raise SymbolNotFound(f"No market data for {sym} ({yf_sym}) on Yahoo Finance")

    gaps: List[str] = []
    session = md.market_session()
    tech = compute_technicals(daily, session["is_open"])
    if not tech.get("available"):
        gaps.append("price history")

    price = quote.get("price") or (daily[-1]["close"] if daily else None)
    prev = quote.get("prev_close") or (daily[-2]["close"] if len(daily) > 1 else None)
    currency = info.get("financialCurrency") or "INR"
    stmts = base["stmts"] or {}
    if not stmts:
        gaps.append("financial statements")

    ratios = derive_ratios(stmts, info)
    # Yahoo's trailing-twelve-month ratios are what the peer table uses, so the rating
    # compares like with like; the statement-based figures stay for the history checks.
    for key, src in (("roe_ttm", "returnOnEquity"), ("net_margin_ttm", "profitMargins"), ("op_margin_ttm", "operatingMargins")):
        v = safe_float(info.get(src))
        ratios[key] = round(v * 100, 2) if v is not None else None
    me_snap = peer_snapshot(sym) or {}
    peers = find_peers(nse_sym, info) if info else []
    if len(peers) < 2:
        gaps.append("peer comparison")

    analyst_raw = base["analyst"] or {}
    targets = analyst_raw.get("targets") or {}
    ratings = analyst_raw.get("ratings")
    t_mean = targets.get("mean") or safe_float(info.get("targetMeanPrice"))
    n_ratings = sum(ratings.values()) if ratings else int(safe_float(info.get("numberOfAnalystOpinions")) or 0) or None
    buy_pct = round((ratings["strongBuy"] + ratings["buy"]) / sum(ratings.values()) * 100, 1) if ratings else None
    if t_mean is None:
        gaps.append("analyst price target")
    if ratings is None:
        gaps.append("analyst rating counts")

    news = build_news(base["news"] or [], sym)
    if news["total"] == 0:
        gaps.append("news")

    esg_mgmt = get_esg_and_management_bundle(sym, sector=info.get("sector") or "", yahoo_esg=base["esg_y"] or {})
    gov = base["gov"] or {"available": False, "links": nse_data.filing_links(nse_sym)}
    if not gov.get("available"):
        gaps.append("NSE shareholding / pledge")

    sector_txt = f"{info.get('sector') or ''} {info.get('industry') or ''}".lower()
    is_fin = any(w in sector_txt for w in ("financial", "bank", "insurance", "credit", "capital markets"))
    forensic = forensics.run_all(stmts, is_fin)
    shares = safe_float(info.get("sharesOutstanding")) or safe_float(info.get("impliedSharesOutstanding"))
    per_share = {
        "eps_ttm": _round(safe_float(info.get("trailingEps")), 2),
        "eps_forward": _round(safe_float(info.get("forwardEps")), 2),
        "bvps": _round(safe_float(info.get("bookValue")), 2),
        "shares": shares,
        "ebitda": safe_float(info.get("ebitda")),
        "total_debt": safe_float(info.get("totalDebt")),
        "total_cash": safe_float(info.get("totalCash")),
        "fcf": ratios.get("fcf"),
        "fcf_ps": _round(ratios["fcf"] / shares, 2) if ratios.get("fcf") is not None and shares else None,
        "earnings_growth_fwd": safe_float(info.get("earningsGrowth")),
    }
    if per_share["eps_ttm"] is None and price and pe_raw_guard(info):
        per_share["eps_ttm"] = _round(price / safe_float(info.get("trailingPE")), 2)
    macro_ctx = macro.for_company(info.get("sector"), info.get("industry"), base.get("macro") or {})
    if not macro_ctx.get("available"):
        gaps.append("market and sector context")

    mcap = safe_float(info.get("marketCap")) or quote.get("market_cap")
    pe = safe_float(info.get("trailingPE"))
    hi52 = tech.get("high_52w") or quote.get("year_high")
    lo52 = tech.get("low_52w") or quote.get("year_low")

    bundle = {
        "symbol": sym,
        "ticker": yf_sym,
        "exchange": "BSE" if yf_sym.endswith(".BO") else "NSE",
        "name": info.get("longName") or info.get("shortName") or sym,
        "sector": info.get("sector") or (lookup_stock(sym) or {}).get("sector"),
        "industry": info.get("industry"),
        "cap_segment": cap_segment(mcap),
        "profile": {
            "summary": info.get("longBusinessSummary"),
            "employees": info.get("fullTimeEmployees"),
            "city": info.get("city"), "country": info.get("country"),
            "website": info.get("website"),
        },
        "price": {
            "live": _round(price), "prev_close": _round(prev),
            "day_change": _round(price - prev) if price and prev else None,
            "day_change_pct": _pct(price, prev),
            "day_open": quote.get("open"), "day_high": quote.get("day_high"), "day_low": quote.get("day_low"),
            "volume": quote.get("volume"), "as_of": quote.get("as_of"),
        },
        "session": session,
        "range_52w": {"high": hi52, "low": lo52, "position_pct": tech.get("pos_52w"),
                      "pct_from_high": tech.get("pct_from_high")},
        "valuation": {
            "market_cap": mcap, "market_cap_str": fmt_inr(mcap) if mcap else "—",
            "pe": _round(pe, 1), "forward_pe": _round(safe_float(info.get("forwardPE")), 1),
            "pb": _round(safe_float(info.get("priceToBook")), 2),
            "ev_ebitda": _round(safe_float(info.get("enterpriseToEbitda")), 1),
            "ev_sales": _round(safe_float(info.get("enterpriseToRevenue")), 2),
            "peg": _round(safe_float(info.get("trailingPegRatio")), 2),
            "div_yield": dividend_yield_pct(info),
            "beta": _round(safe_float(info.get("beta")), 2),
            "book_value": _round(safe_float(info.get("bookValue")), 2),
            "matrix": valuation_matrix(me_snap, peers),
        },
        "ratios": ratios,
        "technicals": tech,
        "chart": chart_series(base["chart"] if base["chart"] is not None else daily[-252:]),
        "chart_timeframe": timeframe,
        "peers": peers,
        "analyst": {
            "consensus": (info.get("recommendationKey") or "").replace("_", " ").upper() or None,
            "num_analysts": n_ratings,
            "ratings": ratings,
            "buy_pct": buy_pct,
            "target_mean": _round(t_mean),
            "target_high": _round(targets.get("high") or safe_float(info.get("targetHighPrice"))),
            "target_low": _round(targets.get("low") or safe_float(info.get("targetLowPrice"))),
            "upside_pct": _pct(t_mean, price) if t_mean and price else None,
        },
        "news": news,
        "esg": esg_mgmt["esg"],
        "management": esg_mgmt["management"],
        "governance": gov,
        "holders": base["holders"] or {},
        "is_financial": is_fin,
        "forensics": forensic,
        "per_share": per_share,
        "estimates": {k: analyst_raw.get(k) for k in ("eps_revisions", "eps_trend", "growth_estimates")},
        "macro": macro_ctx,
        "data_gaps": gaps,
        "sources": {
            "market": f"Yahoo Finance via yfinance {md.YF_VERSION}",
            "governance": "NSE India public filings" if gov.get("available") else None,
        },
    }
    return bundle


def pe_raw_guard(info: Dict[str, Any]) -> bool:
    pe = safe_float(info.get("trailingPE"))
    return pe is not None and pe > 0


def fetch_statements(raw_symbol: str) -> Dict[str, Any]:
    yf_sym = md.normalize_symbol(raw_symbol)
    info = md.get_info(yf_sym)
    stmts = md.get_statements(yf_sym)
    if not stmts:
        raise SymbolNotFound(f"No financial statements for {raw_symbol} on Yahoo Finance")
    cur = info.get("financialCurrency") or "INR"
    out = {"symbol": md.display_symbol(yf_sym), "currency": cur, "ratios": derive_ratios(stmts, info)}
    for kind in ("income", "balance", "cashflow"):
        for freq in ("annual", "quarterly"):
            out[f"{kind}_{freq}"] = build_statement(stmts.get(f"{kind}_{freq}"), kind, freq == "quarterly", cur)
    return out


def fetch_peers(raw_symbol: str, extra: Optional[List[str]] = None) -> Dict[str, Any]:
    yf_sym = md.normalize_symbol(raw_symbol)
    sym = md.display_symbol(yf_sym)
    info = md.get_info(yf_sym)
    if not info:
        raise SymbolNotFound(f"No data for {raw_symbol}")
    me = peer_snapshot(sym) or {}
    nse_sym = yf_sym[:-3] if yf_sym.endswith((".NS", ".BO")) else sym
    peers = find_peers(nse_sym, info, limit=8, extra=extra)
    return {"symbol": sym, "company": me, "peers": peers, "matrix": valuation_matrix(me, peers),
            "medians": {k: peer_median(peers, k) for k in PEER_FIELDS}}


def fetch_stock_history(raw_symbol: str, timeframe: str = "1y") -> Dict[str, Any]:
    yf_sym = md.normalize_symbol(raw_symbol)
    bars = md.get_history(yf_sym, timeframe)
    if not bars:
        raise SymbolNotFound(f"No price history for {raw_symbol}")
    return {"symbol": md.display_symbol(yf_sym), "timeframe": timeframe, **chart_series(bars)}


INDICES = [
    ("^NSEI", "NIFTY 50"), ("^BSESN", "SENSEX"), ("^NSEBANK", "BANK NIFTY"),
    ("^CNXIT", "NIFTY IT"), ("USDINR=X", "USD/INR"), ("^INDIAVIX", "INDIA VIX"), ("BZ=F", "BRENT"),
]


def fetch_market_indices() -> List[Dict[str, Any]]:
    def _f():
        data = md.batch_daily([s for s, _ in INDICES], period="5d")
        out = []
        for s, name in INDICES:
            bars = data.get(s) or []
            if len(bars) >= 2:
                last, prev = bars[-1]["close"], bars[-2]["close"]
                out.append({"symbol": s, "name": name, "price": last, "change_pct": _pct(last, prev)})
        return out
    return md.cached("indices", "indices", _f) or []


def search_symbols(query: str) -> List[Dict[str, Any]]:
    q = query.strip().upper()
    if not q:
        return NSE_UNIVERSE[:10]
    local = search_local(q, max_results=10)
    if len(local) < 5 and len(q) >= 2:
        for r in md.search(q):
            if not any(l["symbol"] == r["symbol"] for l in local):
                local.append(r)
            if len(local) >= 10:
                break
    return local[:10]
