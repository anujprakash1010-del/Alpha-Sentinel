"""Alpha Sentinel - walk-forward backtest of the Sentinel Rating.

What it does
  At the last trading day of every month it rebuilds, for every stock in the
  NSE universe, the same evidence bundle the live app builds - but using ONLY
  what was knowable on that day:
    * prices up to that day (technicals, momentum, 52-week range, volatility),
    * annual statements only once they were published (period end + 75 days),
      quarterly statements after period end + 50 days,
    * peers = the other universe stocks in the same sector on that day,
    * market regime and sector ranks from index prices up to that day,
    * rupee and crude moves over the prior 3 months.
  It then runs the production rating code (methodology.evaluate) unchanged and
  records the verdict, the scores and the stock's return over the following
  1, 3, 6 and 12 months against NIFTY 50.

What it cannot replay (no point-in-time history exists for free):
  analyst estimate revisions and targets, news tone, ESG scores, promoter
  pledging and shareholding history. Those inputs are left empty, exactly as
  the live engine treats missing data, so the backtest measures the remaining
  six pillars.

Known biases, reported with the results:
  * survivorship: the universe is today's list, so companies that collapsed or
    were delisted earlier are missing; absolute returns are flattered, the
    comparison between BUY / WATCH / SELL much less so;
  * Yahoo keeps about four years of annual statements, so the full model can
    only be tested from mid-2023; before that the rating runs on price,
    risk and market pillars only ("price-only era");
  * no costs, taxes or slippage; equal weight within each group.

Run:  POST /api/backtest/run  (from the app)  or  python3 backtest.py
"""
from __future__ import annotations

import bisect
import json
import logging
import math
import os
import statistics
import threading
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

import data_sources as ds
import forensics
import macro
import market_data as md
import methodology
from nse_universe import NSE_UNIVERSE

logger = logging.getLogger("alpha_sentinel.backtest")

BASE = Path(__file__).resolve().parent
OUT_DIR = Path(os.getenv("ALPHA_DATA_DIR", str(BASE))) / "backtest"
RESULTS = OUT_DIR / "results.json"
ROWS = OUT_DIR / "rows.csv"

ANNUAL_LAG = 75     # days after the financial year end before results are public (SEBI: 60 days + slack)
QUARTER_LAG = 50    # days after quarter end (SEBI: 45 days + slack)
HORIZONS = {"1m": 21, "3m": 63, "6m": 126, "12m": 252}

SECTOR_TO_INDEX = {
    "Financials": "finserv", "Insurance": "finserv", "Technology": "it", "Healthcare": "pharma",
    "Industrials": "infra", "Automobile": "auto", "Chemicals": "commodities", "FMCG": "fmcg",
    "Consumer Durables": "durables", "Energy": "energy", "Power": "energy", "Metals": "metal",
    "Consumer Services": "durables", "Cement": "commodities", "Telecom": "infra", "Defence": "psu",
    "Real Estate": "realty", "Infrastructure": "infra", "Logistics": "infra", "Textiles": "durables",
    "Mining": "metal", "Media": "media", "Diversified": "commodities", "Retail": "durables",
    "Aviation": "airlines", "Trading": "commodities",
}

STATE: Dict[str, Any] = {"running": False, "stage": "idle", "done": 0, "total": 0, "error": None,
                         "started": None, "finished": None}
_lock = threading.Lock()


# ---------------------------------------------------------------------------
# data
# ---------------------------------------------------------------------------
def _download(symbols: List[str], period: str = "10y") -> Dict[str, pd.DataFrame]:
    out: Dict[str, pd.DataFrame] = {}
    for i in range(0, len(symbols), 40):
        chunk = symbols[i:i + 40]
        STATE["stage"] = f"downloading prices {i + len(chunk)}/{len(symbols)}"
        for attempt in range(3):
            try:
                df = md.yf.download(chunk, period=period, interval="1d", progress=False, threads=True,
                                    group_by="ticker", auto_adjust=True)
                break
            except Exception as e:  # noqa: BLE001 - retry, Yahoo throttles bursts
                logger.warning("download failed (%s), retrying", e)
                time.sleep(3 + attempt * 4)
                df = None
        if df is None or df.empty:
            continue
        for s in chunk:
            try:
                sub = df[s] if isinstance(df.columns, pd.MultiIndex) else df
            except KeyError:
                continue
            sub = sub.dropna(subset=["Close"])
            if len(sub) > 60:
                sub.index = pd.to_datetime(sub.index).tz_localize(None) if sub.index.tz is not None else pd.to_datetime(sub.index)
                out[s] = sub
        time.sleep(1.0)
    return out


def _bars(df: pd.DataFrame) -> List[Dict[str, Any]]:
    o, h, l, c, v = (df[k].tolist() for k in ("Open", "High", "Low", "Close", "Volume"))
    return [{"time": d.strftime("%Y-%m-%d"), "open": o[i] or c[i], "high": h[i] or c[i], "low": l[i] or c[i],
             "close": c[i], "volume": int(v[i] or 0)} for i, d in enumerate(df.index)]


def slice_stmts(stmts: Dict[str, Any], t: date) -> Dict[str, Any]:
    """Keep only statement periods that had been published by date t."""
    out = {}
    for key, block in (stmts or {}).items():
        periods = block.get("periods") or []
        lag = ANNUAL_LAG if "annual" in key else QUARTER_LAG
        idx = None
        for i, p in enumerate(periods):
            try:
                pd_ = datetime.strptime(p[:10], "%Y-%m-%d").date()
            except ValueError:
                continue
            if pd_ + timedelta(days=lag) <= t:
                idx = i
                break
        if idx is None:
            out[key] = {"periods": [], "items": {}}
        else:
            out[key] = {"periods": periods[idx:], "items": {k: v[idx:] for k, v in (block.get("items") or {}).items()}}
    return out


def _latest(items, keys, i=0):
    for k in keys:
        v = items.get(k)
        if v and len(v) > i and v[i] is not None:
            return v[i]
    return None


# ---------------------------------------------------------------------------
# one stock on one day
# ---------------------------------------------------------------------------
def snapshot(sym: str, meta: Dict[str, Any], bars: List[Dict[str, Any]], dates: List[str], t: date,
             stmts: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    k = bisect.bisect_right(dates, t.strftime("%Y-%m-%d"))
    if k < 260:
        return None
    window = bars[max(0, k - 320):k]
    tech = ds.compute_technicals(window, session_open=False)
    price = window[-1]["close"]
    sl = slice_stmts(stmts, t)
    inc = (sl.get("income_annual") or {}).get("items", {})
    bal = (sl.get("balance_annual") or {}).get("items", {})
    cf = (sl.get("cashflow_annual") or {}).get("items", {})
    is_fin = meta["sector"] in ("Financials", "Insurance")
    ratios = ds.derive_ratios(sl, {}) if inc else {}
    shares = _latest(bal, ["OrdinarySharesNumber", "ShareIssued"]) or _latest(inc, ["DilutedAverageShares", "BasicAverageShares"])
    eps = _latest(inc, ["DilutedEPS", "BasicEPS"])
    pat = _latest(inc, ["NetIncomeCommonStockholders", "NetIncome"])
    if eps is None and pat is not None and shares:
        eps = pat / shares
    equity = _latest(bal, ["StockholdersEquity", "CommonStockEquity"])
    ebitda = _latest(inc, ["EBITDA", "NormalizedEBITDA"])
    debt = _latest(bal, ["TotalDebt"])
    cash = _latest(bal, ["CashAndCashEquivalents", "CashCashEquivalentsAndShortTermInvestments"])
    fcf = _latest(cf, ["FreeCashFlow"])
    rev = _latest(inc, ["TotalRevenue", "OperatingRevenue"])
    pe = price / eps if eps and eps > 0 else None
    bvps = equity / shares if equity and shares else None
    pb = price / bvps if bvps and bvps > 0 else None
    ev_ebitda = None
    if ebitda and ebitda > 0 and shares:
        ev_ebitda = (price * shares + (debt or 0) - (cash or 0)) / ebitda
    snap = {
        "symbol": sym, "sector": meta["sector"], "price": price,
        "pe": pe, "pb": pb, "ev_ebitda": ev_ebitda if ev_ebitda and ev_ebitda > 0 else None,
        "roe": ratios.get("roe"), "net_margin": ratios.get("net_margin"),
        "rev_growth": ratios.get("revenue_growth"), "earn_growth": ratios.get("eps_growth") or ratios.get("pat_growth"),
        "de": ratios.get("debt_to_equity"), "ret_1y": tech.get("ret_1y"), "div_yield": None,
        "op_margin": (ebitda / rev * 100) if ebitda and rev else None,
    }
    bundle = {
        "symbol": sym, "name": meta.get("name"), "sector": meta["sector"], "industry": "",
        "is_financial": is_fin,
        "price": {"live": price},
        "ratios": ratios,
        "valuation": {"pe": pe, "pb": pb, "ev_ebitda": snap["ev_ebitda"], "div_yield": None, "beta": None},
        "per_share": {"eps_ttm": eps, "bvps": bvps, "shares": shares, "ebitda": ebitda, "total_debt": debt,
                      "total_cash": cash, "fcf": fcf, "fcf_ps": (fcf / shares) if fcf is not None and shares else None,
                      "earnings_growth_fwd": None},
        "technicals": tech,
        "range_52w": {"position_pct": tech.get("pos_52w"), "pct_from_high": tech.get("pct_from_high")},
        "analyst": {}, "estimates": {}, "news": {}, "governance": {}, "esg": {}, "management": {},
        "forensics": forensics.run_all(sl, is_fin) if inc else {"available": False},
    }
    return {"snap": snap, "bundle": bundle}


def market_at(t: date, idx: Dict[str, List[Dict[str, Any]]], idx_dates: Dict[str, List[str]]) -> Dict[str, Any]:
    def upto(key):
        bars = idx.get(key) or []
        k = bisect.bisect_right(idx_dates.get(key) or [], t.strftime("%Y-%m-%d"))
        return bars[:k]
    n = macro._series_stats(upto("^NSEI")[-300:])
    if not n:
        return {"available": False}
    out = {"available": True, "nifty": n, "regime": macro._regime(n)}
    vix = macro._series_stats(upto("^INDIAVIX")[-300:])
    if vix:
        out["vix"] = {"last": vix["last"]}
    secs = []
    for key, name, syms in macro.SECTOR_INDICES:
        st = macro._series_stats(upto(syms[0])[-300:])
        if st and st["ret_3m"] is not None and n["ret_3m"] is not None:
            rel3 = st["ret_3m"] - n["ret_3m"]
            rel6 = (st["ret_6m"] - n["ret_6m"]) if st["ret_6m"] is not None and n["ret_6m"] is not None else rel3
            secs.append({"key": key, "name": name, "rel_3m": round(rel3, 2), "rel_6m": round(rel6, 2), "rs": 0.6 * rel3 + 0.4 * rel6})
    secs.sort(key=lambda s: -s["rs"])
    for i, s in enumerate(secs):
        s["rank"] = i + 1
    out["sectors"] = secs
    factors = []
    fx = macro._series_stats(upto("INR=X")[-300:])
    if fx and fx["ret_3m"] is not None and abs(fx["ret_3m"]) >= 1.5:
        factors.append({"key": "inr_weak", "sign": 1 if fx["ret_3m"] > 0 else -1, "evidence": f"USD/INR {fx['ret_3m']:+.1f}%"})
    oil = macro._series_stats(upto("BZ=F")[-300:])
    if oil and oil["ret_3m"] is not None and abs(oil["ret_3m"]) >= 8:
        factors.append({"key": "crude_up", "sign": 1 if oil["ret_3m"] > 0 else -1, "evidence": f"Brent {oil['ret_3m']:+.1f}%"})
    out["factors"] = factors
    return out


def company_macro(mk: Dict[str, Any], sector: str) -> Dict[str, Any]:
    if not mk.get("available"):
        return {"available": False}
    key = SECTOR_TO_INDEX.get(sector)
    idx_key = "energy" if key == "airlines" else key
    me = next((s for s in mk.get("sectors") or [] if s["key"] == idx_key), None)
    sens = macro.SENSITIVITY.get(key or "", {})
    impacts = [{"factor": f["key"], "text": f["key"], "evidence": f["evidence"], "effect": sens.get(f["key"], 0) * f["sign"]}
               for f in mk.get("factors") or []]
    out = {"available": True, "sector_key": key, "regime": mk["regime"], "nifty": mk["nifty"], "vix": mk.get("vix"),
           "impacts": impacts}
    if me:
        out["sector"] = {**me, "of": len(mk["sectors"])}
    return out


# ---------------------------------------------------------------------------
# the run
# ---------------------------------------------------------------------------
def month_ends(dates: List[str], start: str, end_cut: str) -> List[date]:
    out, last = [], None
    for d in dates:
        if d < start or d > end_cut:
            continue
        ym = d[:7]
        if last and last[:7] != ym:
            out.append(datetime.strptime(last, "%Y-%m-%d").date())
        last = d
    return out


def fwd_return(bars, dates, t: date, n: int) -> Optional[float]:
    k = bisect.bisect_right(dates, t.strftime("%Y-%m-%d")) - 1
    if k < 0 or k + n >= len(bars):
        return None
    a, b = bars[k]["close"], bars[k + n]["close"]
    return (b / a - 1) * 100 if a else None


def run(limit: Optional[int] = None, start: str = "2017-01-01") -> Dict[str, Any]:
    with _lock:
        if STATE["running"]:
            return STATE
        STATE.update({"running": True, "stage": "starting", "done": 0, "total": 0, "error": None,
                      "started": datetime.now().isoformat(timespec="seconds"), "finished": None})
    try:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        uni = NSE_UNIVERSE[:limit] if limit else NSE_UNIVERSE
        yf_syms = {u["symbol"]: md.normalize_symbol(u["symbol"]) for u in uni}
        index_syms = ["^NSEI", "^INDIAVIX", "INR=X", "BZ=F"] + [s[2][0] for s in macro.SECTOR_INDICES]
        prices = _download(list(yf_syms.values()) + index_syms)
        idx = {s: _bars(prices[s]) for s in index_syms if s in prices}
        idx_dates = {s: [b["time"] for b in v] for s, v in idx.items()}
        if "^NSEI" not in idx:
            raise RuntimeError("NIFTY 50 history could not be downloaded")

        stmts: Dict[str, Dict[str, Any]] = {}
        names = list(yf_syms.items())
        from concurrent.futures import ThreadPoolExecutor, as_completed

        def _one(item):
            sym, ys = item
            try:
                return sym, md.get_statements(ys) or {}
            except Exception as e:  # noqa: BLE001
                logger.info("statements %s failed: %s", sym, e)
                return sym, {}
        with ThreadPoolExecutor(max_workers=3) as ex:
            futs = [ex.submit(_one, it) for it in names]
            for i, f in enumerate(as_completed(futs)):
                sym, st = f.result()
                stmts[sym] = st
                STATE["stage"] = f"reading financial statements {i + 1}/{len(names)}"

        bars = {sym: _bars(prices[ys]) for sym, ys in yf_syms.items() if ys in prices}
        bdates = {sym: [b["time"] for b in v] for sym, v in bars.items()}
        meta = {u["symbol"]: u for u in uni}
        nifty, ndates = idx["^NSEI"], idx_dates["^NSEI"]
        last_day = ndates[-1]
        rebal = month_ends(ndates, start, last_day)
        STATE["total"] = len(rebal)
        rows: List[Dict[str, Any]] = []
        for di, t in enumerate(rebal):
            STATE["stage"] = f"rating every stock as of {t.isoformat()}"
            mk = market_at(t, idx, idx_dates)
            snaps = {}
            for sym in bars:
                try:
                    s = snapshot(sym, meta[sym], bars[sym], bdates[sym], t, stmts.get(sym) or {})
                except Exception as e:  # noqa: BLE001 - one bad stock must not stop the run
                    logger.debug("snapshot %s %s: %s", sym, t, e)
                    s = None
                if s:
                    snaps[sym] = s
            by_sector: Dict[str, List[Dict[str, Any]]] = {}
            for sym, s in snaps.items():
                by_sector.setdefault(s["snap"]["sector"], []).append(s["snap"])
            nf = {h: fwd_return(nifty, ndates, t, n) for h, n in HORIZONS.items()}
            for sym, s in snaps.items():
                b = s["bundle"]
                b["peers"] = [p for p in by_sector.get(b["sector"], []) if p["symbol"] != sym]
                b["macro"] = company_macro(mk, b["sector"])
                try:
                    a = methodology.evaluate(b)
                except Exception as e:  # noqa: BLE001
                    logger.debug("evaluate %s %s: %s", sym, t, e)
                    continue
                d = a["decision"]
                row = {"date": t.isoformat(), "symbol": sym, "sector": b["sector"], "verdict": d["verdict"],
                       "overall": d["scores"]["overall"], "long_term": d["scores"]["long_term"],
                       "short_term": d["scores"]["short_term"], "coverage": d["data_coverage"],
                       "hard_flag": any(f["level"] == "hard" for f in d["red_flags"]),
                       "fundamentals": bool(b["ratios"]),
                       "fv_upside": a["fair_value"].get("upside_pct") if a["fair_value"].get("available") else None}
                for k, p in a["pillars"].items():
                    row[f"p_{k}"] = p["score"]
                for h, n in HORIZONS.items():
                    r = fwd_return(bars[sym], bdates[sym], t, n)
                    row[f"ret_{h}"] = round(r, 3) if r is not None else None
                    row[f"xs_{h}"] = round(r - nf[h], 3) if r is not None and nf[h] is not None else None
                rows.append(row)
            STATE["done"] = di + 1
        df = pd.DataFrame(rows)
        df.to_csv(ROWS, index=False)
        STATE["stage"] = "analysing"
        res = analyse(df)
        res["meta"] = {"universe": len(uni), "stocks_with_prices": len(bars), "rebalances": len(rebal),
                       "first": rebal[0].isoformat() if rebal else None, "last": rebal[-1].isoformat() if rebal else None,
                       "annual_lag_days": ANNUAL_LAG, "quarter_lag_days": QUARTER_LAG,
                       "generated": datetime.now().isoformat(timespec="seconds"), "engine": methodology.ENGINE}
        RESULTS.write_text(json.dumps(_clean(res), indent=1))
        STATE.update({"running": False, "stage": "done", "finished": datetime.now().isoformat(timespec="seconds")})
        return res
    except Exception as e:  # noqa: BLE001
        logger.exception("backtest failed")
        STATE.update({"running": False, "stage": "failed", "error": str(e)[:300]})
        return STATE


# ---------------------------------------------------------------------------
# analysis
# ---------------------------------------------------------------------------
PILLARS = list(methodology.PILLARS)


def _stats(x: pd.Series) -> Dict[str, Any]:
    x = x.dropna()
    if len(x) < 5:
        return {"n": int(len(x))}
    return {"n": int(len(x)), "mean": round(float(x.mean()), 2), "median": round(float(x.median()), 2),
            "hit": round(float((x > 0).mean() * 100), 1)}


def _ic(df: pd.DataFrame, col: str, target: str) -> Dict[str, Any]:
    ics = []
    for _, g in df.groupby("date"):
        g = g[[col, target]].dropna()
        if len(g) >= 20 and g[col].nunique() > 3:
            ics.append(g[col].rank().corr(g[target].rank()))
    ics = [i for i in ics if i == i]
    if len(ics) < 3:
        return {"months": len(ics)}
    m, s = statistics.mean(ics), statistics.pstdev(ics) or 1e-9
    return {"months": len(ics), "mean": round(m, 3), "t": round(m / s * math.sqrt(len(ics)), 2),
            "positive": round(sum(1 for i in ics if i > 0) / len(ics) * 100, 1)}


def _quintiles(df: pd.DataFrame, col: str, target: str) -> List[Dict[str, Any]]:
    parts = []
    for _, g in df.groupby("date"):
        g = g[[col, target]].dropna()
        if len(g) < 25:
            continue
        g = g.assign(q=pd.qcut(g[col].rank(method="first"), 5, labels=[1, 2, 3, 4, 5]))
        parts.append(g)
    if not parts:
        return []
    allq = pd.concat(parts)
    out = []
    for q in (1, 2, 3, 4, 5):
        x = allq[allq["q"] == q][target]
        out.append({"quintile": q, **_stats(x)})
    return out


def composite(df: pd.DataFrame, lt_w: Dict[str, float], st_w: Dict[str, float], blend: float) -> pd.Series:
    def wavg(weights):
        num = sum(df[f"p_{k}"].fillna(0) * w * df[f"p_{k}"].notna() for k, w in weights.items())
        den = sum(w * df[f"p_{k}"].notna() for k, w in weights.items())
        return num / den.replace(0, float("nan"))
    lt, st = wavg(lt_w), wavg(st_w)
    out = blend * lt + (1 - blend) * st
    return out.where(lt.notna(), st)


def analyse(df: pd.DataFrame) -> Dict[str, Any]:
    res: Dict[str, Any] = {"eras": {}}
    if df.empty:
        return res
    eras = {"full_model": df[df["fundamentals"]], "price_only": df[~df["fundamentals"]], "all": df}
    for name, d in eras.items():
        if d.empty:
            continue
        e: Dict[str, Any] = {"rows": int(len(d)), "months": int(d["date"].nunique()),
                             "first": d["date"].min(), "last": d["date"].max()}
        e["by_verdict"] = {}
        for v in ("BUY", "WATCH", "SELL"):
            g = d[d["verdict"] == v]
            e["by_verdict"][v] = {h: _stats(g[f"xs_{h}"]) for h in HORIZONS} | {"share": round(len(g) / len(d) * 100, 1)}
        e["quintiles_3m"] = _quintiles(d, "overall", "xs_3m")
        e["quintiles_6m"] = _quintiles(d, "overall", "xs_6m")
        e["ic"] = {h: _ic(d, "overall", f"xs_{h}") for h in ("1m", "3m", "6m", "12m")}
        e["pillar_ic_3m"] = {k: _ic(d, f"p_{k}", "xs_3m") for k in PILLARS}
        e["pillar_ic_6m"] = {k: _ic(d, f"p_{k}", "xs_6m") for k in PILLARS}
        e["lt_ic_6m"] = _ic(d, "long_term", "xs_6m")
        e["st_ic_3m"] = _ic(d, "short_term", "xs_3m")
        res["eras"][name] = e
    # weighting variants on the full-model era, tuned on the first half and checked on the second
    d = eras["full_model"].copy()
    if d["date"].nunique() >= 8:
        months = sorted(d["date"].unique())
        cut = months[len(months) // 2]
        train, test = d[d["date"] < cut], d[d["date"] >= cut]
        ic_train = {k: (_ic(train, f"p_{k}", "xs_3m").get("mean") or 0) for k in PILLARS}
        tuned_lt = {k: max(0.02, ic_train[k]) for k in methodology.LT_WEIGHTS}
        tuned_st = {k: max(0.02, ic_train[k]) for k in methodology.ST_WEIGHTS}
        variants = {
            "current": (methodology.LT_WEIGHTS, methodology.ST_WEIGHTS, methodology.BLEND["long_term"]),
            "v5_original": ({"quality": 0.26, "growth": 0.20, "valuation": 0.24, "health": 0.15, "governance": 0.15},
                            {"momentum": 0.42, "revisions": 0.28, "macro": 0.30}, 0.65),
            "equal": ({k: 1 for k in methodology.LT_WEIGHTS}, {k: 1 for k in methodology.ST_WEIGHTS}, 0.5),
            "fundamentals_only": (methodology.LT_WEIGHTS, methodology.ST_WEIGHTS, 1.0),
            "price_only": (methodology.LT_WEIGHTS, methodology.ST_WEIGHTS, 0.0),
            "ic_tuned_on_first_half": (tuned_lt, tuned_st, 0.5),
        }
        out = {}
        for name, (lw, sw, bl) in variants.items():
            col = f"v_{name}"
            test = test.assign(**{col: composite(test, lw, sw, bl)})
            train = train.assign(**{col: composite(train, lw, sw, bl)})
            q = _quintiles(test, col, "xs_3m")
            spread = (q[-1].get("mean", 0) - q[0].get("mean", 0)) if len(q) == 5 else None
            out[name] = {"weights": {"long_term": lw, "short_term": sw, "blend_long_term": bl},
                         "train_ic_3m": _ic(train, col, "xs_3m"), "test_ic_3m": _ic(test, col, "xs_3m"),
                         "test_top_minus_bottom_3m": round(spread, 2) if spread is not None else None}
        res["variants"] = {"split_month": cut, "results": out, "train_pillar_ic_3m": ic_train}
    return res


def _clean(o):
    """JSON-safe copy: numpy numbers to float, NaN/inf to None."""
    if isinstance(o, dict):
        return {str(k): _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    if hasattr(o, "item") and not isinstance(o, (str, bytes)):
        try:
            o = o.item()
        except (ValueError, AttributeError):
            pass
    if isinstance(o, float) and (math.isnan(o) or math.isinf(o)):
        return None
    return o


def status() -> Dict[str, Any]:
    out = dict(STATE)
    out["has_results"] = RESULTS.exists()
    return out


def results() -> Optional[Dict[str, Any]]:
    if not RESULTS.exists():
        return None
    try:
        return json.loads(RESULTS.read_text())
    except ValueError:
        return None


def start_background(limit: Optional[int] = None) -> Dict[str, Any]:
    if STATE["running"]:
        return status()
    threading.Thread(target=run, kwargs={"limit": limit}, daemon=True, name="backtest").start()
    time.sleep(0.2)
    return status()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    r = run()
    print(json.dumps({k: r.get(k) for k in ("meta",)}, indent=1, default=str))
