"""Alpha Sentinel - market data access layer.

Every call to Yahoo Finance goes through this module. It gives three things
the rest of the app relies on:

1. A two-level cache (memory + SQLite) with a time-to-live per kind of data,
   so repeat views are instant and a restart does not refetch everything.
2. Parallel fetching (a shared thread pool) so one stock's price, history,
   statements, news and analyst data load at the same time.
3. Clean return values: missing data comes back as None or an empty
   structure, never as an invented number.

TTLs (seconds) are tuned for a single-user research workstation:
quotes 8, intraday history 60, daily history 900, info 600, news 600,
analyst data 3600, statements / holders / ESG 21600 (6 h).
"""
from __future__ import annotations

import json
import logging
import math
import sqlite3

import dbutil
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import pandas as pd
import yfinance as yf

logger = logging.getLogger("alpha_sentinel.market")

BASE_DIR = Path(__file__).resolve().parent
import os
CACHE_DB = Path(os.getenv("ALPHA_DATA_DIR", str(BASE_DIR))) / "data_cache.db"
IST = timezone(timedelta(hours=5, minutes=30))

TTL = {
    "quote": 8,
    "intraday": 60,
    "daily": 900,
    "info": 600,
    "news": 600,
    "analyst": 3600,
    "statements": 21600,
    "holders": 21600,
    "esg": 21600,
    "search": 3600,
    "indices": 20,
    "filing": 30 * 86400,   # an exchange filing never changes once published
    "isin_master": 7 * 86400,
    "macro": 1800,          # market regime, sector indices, currency, crude
    "ipo": 900,             # NSE current / upcoming issues and grey-market premium
}

POOL = ThreadPoolExecutor(max_workers=8, thread_name_prefix="yf")
# Statements fan out from inside POOL tasks; a separate pool means they can never
# wait on workers that are themselves waiting (no nested-pool deadlock).
STMT_POOL = ThreadPoolExecutor(max_workers=6, thread_name_prefix="yf-stmt")

# yfinance changed several shapes between 0.2.x and 1.x; record which we have.
YF_VERSION = getattr(yf, "__version__", "unknown")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def safe_float(val: Any) -> Optional[float]:
    """Float or None. NaN, inf, blanks and junk all become None."""
    if val is None or isinstance(val, bool):
        return None
    try:
        f = float(val)
    except (TypeError, ValueError):
        return None
    if math.isnan(f) or math.isinf(f):
        return None
    return f


def now_ist() -> datetime:
    return datetime.now(IST)


def market_session(ts: Optional[datetime] = None) -> Dict[str, Any]:
    """NSE cash-market status from the clock (Mon-Fri 09:15-15:30 IST).

    Exchange holidays are not known here, so on a holiday this reports
    'open' during hours; the live quote's timestamp then shows it is stale.
    """
    t = ts or now_ist()
    open_t = t.replace(hour=9, minute=15, second=0, microsecond=0)
    close_t = t.replace(hour=15, minute=30, second=0, microsecond=0)
    weekday = t.weekday() < 5
    if weekday and open_t <= t <= close_t:
        state = "OPEN"
    elif weekday and t < open_t and t >= t.replace(hour=9, minute=0, second=0, microsecond=0):
        state = "PRE-OPEN"
    else:
        state = "CLOSED"
    return {"state": state, "is_open": state == "OPEN", "ist": t.strftime("%H:%M:%S")}


def _json_default(o: Any):
    if isinstance(o, (datetime, pd.Timestamp)):
        return o.isoformat()
    if hasattr(o, "item"):
        return o.item()
    return str(o)


# ---------------------------------------------------------------------------
# Two-level cache
# ---------------------------------------------------------------------------
_mem: Dict[str, tuple] = {}
_mem_lock = threading.Lock()
_key_locks: Dict[str, threading.Lock] = {}
_db_lock = threading.Lock()


def _db() -> sqlite3.Connection:
    conn = dbutil.connect(str(CACHE_DB), check_same_thread=False)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute(
        "CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, ts REAL, v TEXT)"
    )
    return conn


def _disk_get(key: str, ttl: float) -> Any:
    try:
        with _db_lock, _db() as conn:
            row = conn.execute("SELECT ts, v FROM kv WHERE k=?", (key,)).fetchone()
        if row and time.time() - row[0] < ttl:
            return json.loads(row[1])
    except Exception as e:  # cache must never break a request
        logger.debug("disk cache read failed for %s: %s", key, e)
    return None


def _disk_put(key: str, value: Any) -> None:
    try:
        payload = json.dumps(value, default=_json_default)
        with _db_lock, _db() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO kv (k, ts, v) VALUES (?, ?, ?)",
                (key, time.time(), payload),
            )
    except Exception as e:
        logger.debug("disk cache write failed for %s: %s", key, e)


def cached(key: str, kind: str, fn: Callable[[], Any], persist: bool = False) -> Any:
    """Return a cached value or compute it once (per-key lock avoids stampedes).

    Empty results (None, {}, []) are cached for a short time only, so a
    transient Yahoo failure is retried soon instead of sticking for hours.
    """
    ttl = TTL[kind]
    now = time.time()
    with _mem_lock:
        hit = _mem.get(key)
        if hit and now - hit[0] < hit[2]:
            return hit[1]
        lock = _key_locks.setdefault(key, threading.Lock())
    with lock:
        with _mem_lock:
            hit = _mem.get(key)
            if hit and time.time() - hit[0] < hit[2]:
                return hit[1]
        if persist:
            disk = _disk_get(key, ttl)
            if disk is not None:
                with _mem_lock:
                    _mem[key] = (time.time(), disk, ttl)
                return disk
        try:
            value = fn()
        except Exception as e:
            logger.warning("fetch failed for %s: %s", key, e)
            value = None
        empty = value is None or (hasattr(value, "__len__") and len(value) == 0)
        eff_ttl = min(ttl, 30) if empty else ttl
        with _mem_lock:
            _mem[key] = (time.time(), value, eff_ttl)
        if persist and not empty:
            _disk_put(key, value)
        return value


def cache_stats() -> Dict[str, Any]:
    with _mem_lock:
        return {"memory_keys": len(_mem)}


def parallel(tasks: Dict[str, Callable[[], Any]], timeout: float = 25.0, pool: Optional[ThreadPoolExecutor] = None) -> Dict[str, Any]:
    """Run several fetchers at once; a slow or failed one returns None."""
    futures = {name: (pool or POOL).submit(fn) for name, fn in tasks.items()}
    out: Dict[str, Any] = {}
    deadline = time.time() + timeout
    for name, fut in futures.items():
        try:
            out[name] = fut.result(timeout=max(0.1, deadline - time.time()))
        except Exception as e:
            logger.warning("parallel task %s failed: %s", name, e)
            out[name] = None
    return out


# ---------------------------------------------------------------------------
# Symbols
# ---------------------------------------------------------------------------
# Renamed / merged NSE symbols -> current Yahoo ticker.
TICKER_ALIASES: Dict[str, str] = {
    "ZOMATO": "ETERNAL.NS",
    "ETERNAL": "ETERNAL.NS",
    "TATAMOTORS": "TMPV.NS",      # renamed Tata Motors Passenger Vehicles, 24 Oct 2025
    "GMRINFRA": "GMRAIRPORT.NS",  # renamed GMR Airports Ltd
    "CENTURYTEX": "ABREL.NS",     # renamed Aditya Birla Real Estate
    "JIOFINANCE": "JIOFIN.NS",
}
DISPLAY_ALIASES = {"ETERNAL": "ZOMATO", "TMPV": "TMPV"}


def normalize_symbol(symbol: str) -> str:
    s = str(symbol or "").strip().upper()
    if not s:
        raise ValueError("empty symbol")
    base = s[:-3] if s.endswith((".NS", ".BO")) else s
    if base in TICKER_ALIASES and not s.endswith(".BO"):
        return TICKER_ALIASES[base]
    if s.startswith("^") or "=" in s or s.endswith((".NS", ".BO")):
        return s
    return f"{s}.NS"


def display_symbol(symbol: str) -> str:
    s = str(symbol or "").strip().upper()
    for suf in (".NS", ".BO"):
        if s.endswith(suf):
            s = s[: -len(suf)]
    return DISPLAY_ALIASES.get(s, s)


_tickers: Dict[str, yf.Ticker] = {}


def ticker(yf_symbol: str) -> yf.Ticker:
    with _mem_lock:
        tk = _tickers.get(yf_symbol)
        if tk is None:
            tk = yf.Ticker(yf_symbol)
            _tickers[yf_symbol] = tk
        return tk


# ---------------------------------------------------------------------------
# Fetchers (each returns plain Python data, JSON-safe)
# ---------------------------------------------------------------------------
def get_info(sym: str) -> Dict[str, Any]:
    def _f():
        info = ticker(sym).info or {}
        # Yahoo returns a tiny stub dict for unknown symbols
        if not info or (info.get("regularMarketPrice") is None and info.get("currentPrice") is None
                        and info.get("previousClose") is None and not info.get("longName")):
            return {}
        return {k: v for k, v in info.items() if isinstance(v, (str, int, float, bool, type(None)))}
    return cached(f"info:{sym}", "info", _f, persist=True) or {}


def _df_to_ohlc(df: Optional[pd.DataFrame]) -> List[Dict[str, Any]]:
    if df is None or len(df) == 0:
        return []
    df = df.dropna(subset=["Close"])
    out = []
    intraday = False
    if len(df.index) > 1:
        try:
            intraday = (df.index[1] - df.index[0]) < pd.Timedelta(days=1)
        except Exception:
            intraday = False
    for idx, row in df.iterrows():
        c = safe_float(row.get("Close"))
        if c is None:
            continue
        o = safe_float(row.get("Open")) or c
        h = safe_float(row.get("High")) or max(o, c)
        l = safe_float(row.get("Low")) or min(o, c)
        ts = pd.Timestamp(idx)
        if intraday:
            if ts.tzinfo is not None:
                ts = ts.tz_convert("Asia/Kolkata").tz_localize(None)
            # IST wall-clock encoded as UTC seconds, so the chart shows Indian time
            time_key: Any = int(ts.timestamp())
        else:
            time_key = ts.strftime("%Y-%m-%d")
        out.append({
            "time": time_key,
            "open": round(o, 2), "high": round(h, 2), "low": round(l, 2), "close": round(c, 2),
            "volume": int(safe_float(row.get("Volume")) or 0),
        })
    return out


HISTORY_SPECS = {
    "1d": ("1d", "5m", "intraday"),
    "5d": ("5d", "15m", "intraday"),
    "1m": ("1mo", "1d", "daily"),
    "3m": ("3mo", "1d", "daily"),
    "6m": ("6mo", "1d", "daily"),
    "1y": ("1y", "1d", "daily"),
    "2y": ("2y", "1d", "daily"),
    "5y": ("5y", "1wk", "daily"),
    "max": ("max", "1mo", "daily"),
}


def get_history(sym: str, tf: str = "1y") -> List[Dict[str, Any]]:
    period, interval, kind = HISTORY_SPECS.get(tf, HISTORY_SPECS["1y"])

    def _f():
        df = ticker(sym).history(period=period, interval=interval, auto_adjust=False)
        return _df_to_ohlc(df)
    return cached(f"hist:{sym}:{tf}", kind, _f) or []


def get_quote(sym: str) -> Dict[str, Any]:
    """Latest price. fast_info first (one light call), 1-minute bars as backup."""
    def _f():
        tk = ticker(sym)
        q: Dict[str, Any] = {}
        try:
            fi = tk.fast_info
            def g(attr):
                try:
                    return getattr(fi, attr)
                except Exception:
                    return None
            q = {
                "price": safe_float(g("last_price")),
                "prev_close": safe_float(g("previous_close")),
                "open": safe_float(g("open")),
                "day_high": safe_float(g("day_high")),
                "day_low": safe_float(g("day_low")),
                "volume": safe_float(g("last_volume")),
                "year_high": safe_float(g("year_high")),
                "year_low": safe_float(g("year_low")),
                "market_cap": safe_float(g("market_cap")),
                "currency": g("currency"),
            }
        except Exception as e:
            logger.debug("fast_info failed for %s: %s", sym, e)
        if q.get("price") is None:
            df = tk.history(period="5d", interval="1d")
            bars = _df_to_ohlc(df)
            if bars:
                last = bars[-1]
                q.update({
                    "price": last["close"], "open": last["open"], "day_high": last["high"],
                    "day_low": last["low"], "volume": last["volume"],
                    "prev_close": bars[-2]["close"] if len(bars) > 1 else None,
                })
        if q.get("price") is None:
            return {}
        for k in ("price", "prev_close", "open", "day_high", "day_low", "year_high", "year_low"):
            if q.get(k) is not None:
                q[k] = round(q[k], 2)
        p, pc = q["price"], q.get("prev_close")
        q["change"] = round(p - pc, 2) if pc else None
        q["change_pct"] = round((p - pc) / pc * 100, 2) if pc else None
        q["as_of"] = now_ist().isoformat(timespec="seconds")
        return q
    return cached(f"quote:{sym}", "quote", _f) or {}


def _statement_to_rows(df: Optional[pd.DataFrame], max_cols: int = 5) -> Dict[str, Any]:
    """DataFrame (rows=line items, cols=period ends) -> {periods, items{name: [values]}}."""
    if df is None or getattr(df, "empty", True):
        return {"periods": [], "items": {}}
    cols = list(df.columns)[:max_cols]
    periods = []
    for c in cols:
        try:
            periods.append(pd.Timestamp(c).strftime("%Y-%m-%d"))
        except Exception:
            periods.append(str(c)[:10])
    items: Dict[str, List[Optional[float]]] = {}
    for name in df.index:
        vals = [safe_float(df.at[name, c]) for c in cols]
        if any(v is not None for v in vals):
            items[str(name)] = vals
    return {"periods": periods, "items": items}


def get_statements(sym: str) -> Dict[str, Any]:
    """Income, balance sheet and cash flow, annual and quarterly (raw rupees)."""
    def _f():
        tk = ticker(sym)
        out = {}
        specs = {
            "income_annual": lambda: tk.get_income_stmt(freq="yearly"),
            "income_quarterly": lambda: tk.get_income_stmt(freq="quarterly"),
            "balance_annual": lambda: tk.get_balance_sheet(freq="yearly"),
            "balance_quarterly": lambda: tk.get_balance_sheet(freq="quarterly"),
            "cashflow_annual": lambda: tk.get_cash_flow(freq="yearly"),
            "cashflow_quarterly": lambda: tk.get_cash_flow(freq="quarterly"),
        }
        res = parallel(specs, timeout=30, pool=STMT_POOL)
        for k, df in res.items():
            out[k] = _statement_to_rows(df, max_cols=5 if "annual" in k else 8)
        if not any(v["periods"] for v in out.values()):
            return {}
        return out
    return cached(f"stmts:{sym}", "statements", _f, persist=True) or {}


def get_news(sym: str, count: int = 12) -> List[Dict[str, Any]]:
    def _f():
        tk = ticker(sym)
        raw = None
        if hasattr(tk, "get_news"):
            try:
                raw = tk.get_news(count=count)
            except TypeError:
                raw = tk.get_news()
        if raw is None:
            raw = tk.news or []
        items = []
        for a in raw[:count]:
            c = a.get("content") if isinstance(a.get("content"), dict) else a
            title = (c.get("title") or "").strip()
            if not title:
                continue
            pub = c.get("pubDate") or c.get("displayTime") or a.get("providerPublishTime")
            iso = None
            if isinstance(pub, (int, float)):
                iso = datetime.fromtimestamp(pub, tz=IST).isoformat(timespec="minutes")
            elif isinstance(pub, str):
                try:
                    iso = datetime.fromisoformat(pub.replace("Z", "+00:00")).astimezone(IST).isoformat(timespec="minutes")
                except ValueError:
                    iso = None
            provider = (c.get("provider") or {}).get("displayName") if isinstance(c.get("provider"), dict) else None
            url = ((c.get("canonicalUrl") or {}).get("url") if isinstance(c.get("canonicalUrl"), dict) else None) \
                or ((c.get("clickThroughUrl") or {}).get("url") if isinstance(c.get("clickThroughUrl"), dict) else None) \
                or a.get("link") or ""
            items.append({
                "title": title,
                "summary": (c.get("summary") or c.get("description") or "")[:400],
                "publisher": provider or a.get("publisher") or "Yahoo Finance",
                "published": iso,
                "url": url,
            })
        return items
    return cached(f"news:{sym}", "news", _f) or []


def get_analyst(sym: str) -> Dict[str, Any]:
    """Real rating counts (recommendationTrend) and price targets."""
    def _f():
        tk = ticker(sym)
        out: Dict[str, Any] = {}
        try:
            rec = tk.recommendations_summary
            if rec is not None and not rec.empty:
                row = rec.iloc[0]
                if "period" in rec.columns:
                    cur = rec[rec["period"] == "0m"]
                    if not cur.empty:
                        row = cur.iloc[0]
                counts = {k: int(safe_float(row.get(k)) or 0) for k in ("strongBuy", "buy", "hold", "sell", "strongSell")}
                if sum(counts.values()) > 0:
                    out["ratings"] = counts
        except Exception as e:
            logger.debug("recommendations failed for %s: %s", sym, e)
        try:
            t = tk.analyst_price_targets
            if isinstance(t, dict) and t:
                out["targets"] = {k: safe_float(v) for k, v in t.items()}
        except Exception as e:
            logger.debug("targets failed for %s: %s", sym, e)
        # Estimate revisions (Zacks-style): how the consensus EPS for the current
        # and next fiscal year has moved, and how many analysts raised / cut it.
        try:
            rev = getattr(tk, "eps_revisions", None)
            if rev is not None and not rev.empty:
                rows = {}
                for period in rev.index:
                    r = rev.loc[period]
                    rows[str(period)] = {k: safe_float(r.get(k)) for k in
                                         ("upLast7days", "upLast30days", "downLast30days", "downLast7Days")}
                out["eps_revisions"] = rows
        except Exception as e:
            logger.debug("eps_revisions failed for %s: %s", sym, e)
        try:
            tr = getattr(tk, "eps_trend", None)
            if tr is not None and not tr.empty:
                out["eps_trend"] = {str(p): {k: safe_float(tr.loc[p].get(k)) for k in
                                             ("current", "7daysAgo", "30daysAgo", "60daysAgo", "90daysAgo")}
                                    for p in tr.index}
        except Exception as e:
            logger.debug("eps_trend failed for %s: %s", sym, e)
        try:
            ge = getattr(tk, "growth_estimates", None)
            if ge is not None and not ge.empty:
                col = "stockTrend" if "stockTrend" in ge.columns else ge.columns[0]
                out["growth_estimates"] = {str(p): safe_float(ge.loc[p].get(col)) for p in ge.index}
        except Exception as e:
            logger.debug("growth_estimates failed for %s: %s", sym, e)
        return out
    return cached(f"analyst2:{sym}", "analyst", _f, persist=True) or {}


def get_holders(sym: str) -> Dict[str, Any]:
    def _f():
        out: Dict[str, Any] = {}
        tk = ticker(sym)
        try:
            mh = tk.major_holders
            if mh is not None and not mh.empty:
                if "Value" in mh.columns:
                    out = {str(k): safe_float(v) for k, v in mh["Value"].items()}
                else:  # older 0.2.x shape: two unnamed columns
                    for _, r in mh.iterrows():
                        out[str(r.iloc[1])] = safe_float(str(r.iloc[0]).rstrip("%"))
        except Exception as e:
            logger.debug("holders failed for %s: %s", sym, e)
        try:
            ih = tk.institutional_holders
            if ih is not None and not ih.empty:
                out["top_institutions"] = [
                    {"holder": str(r.get("Holder")), "pct": safe_float(r.get("pctHeld"))}
                    for _, r in ih.head(8).iterrows()
                ]
        except Exception:
            pass
        return out
    return cached(f"holders:{sym}", "holders", _f, persist=True) or {}


def get_sustainability(sym: str) -> Dict[str, Any]:
    """Yahoo's ESG risk data (Sustainalytics) where Yahoo publishes it."""
    def _f():
        try:
            df = ticker(sym).sustainability
        except Exception:
            return {}
        if df is None or df.empty:
            return {}
        col = df.columns[0]
        raw = {str(k): v for k, v in df[col].items()}
        keep = ["totalEsg", "environmentScore", "socialScore", "governanceScore",
                "highestControversy", "percentile", "peerGroup", "esgPerformance", "ratingYear", "ratingMonth"]
        out = {}
        for k in keep:
            v = raw.get(k)
            if isinstance(v, dict):
                v = v.get("raw")
            out[k] = v if isinstance(v, str) else safe_float(v)
        return out if out.get("totalEsg") is not None else {}
    return cached(f"esg:{sym}", "esg", _f, persist=True) or {}


def search(query: str, max_results: int = 8) -> List[Dict[str, Any]]:
    def _f():
        res = yf.Search(query, max_results=max_results)
        out = []
        for item in getattr(res, "quotes", []) or []:
            sym = item.get("symbol", "")
            if item.get("quoteType") != "EQUITY":
                continue
            if not (sym.endswith(".NS") or sym.endswith(".BO")):
                continue
            out.append({
                "symbol": display_symbol(sym),
                "yf": sym,
                "name": item.get("longname") or item.get("shortname") or sym,
                "sector": item.get("sectorDisp") or item.get("sector") or "",
                "cap": "",
                "exchange": "BSE" if sym.endswith(".BO") else "NSE",
            })
        return out
    return cached(f"search:{query.upper()}", "search", _f) or []


def batch_daily(symbols: List[str], period: str = "5d") -> Dict[str, List[Dict[str, Any]]]:
    """One yf.download call for many symbols -> {yf_symbol: ohlc rows}."""
    if not symbols:
        return {}
    df = yf.download(symbols, period=period, interval="1d", progress=False,
                     threads=True, group_by="ticker", auto_adjust=False)
    out: Dict[str, List[Dict[str, Any]]] = {}
    if df is None or df.empty:
        return out
    if isinstance(df.columns, pd.MultiIndex):
        lvl0 = set(df.columns.get_level_values(0))
        for s in symbols:
            if s in lvl0:
                out[s] = _df_to_ohlc(df[s])
    else:
        out[symbols[0]] = _df_to_ohlc(df)
    return out
