"""Alpha Sentinel - screener cache, watchlist and portfolio (SQLite: price_cache.db).

* Screener prices: ONE batched yf.download call for all ~50 symbols every
  5 minutes (2 min while the market is open), plus valuation snapshots
  fetched in parallel and cached for 6 hours. Startup no longer blocks on
  50 sequential .info calls.
* Watchlist and portfolio are user-editable and persisted locally.
"""
from __future__ import annotations

import logging
import sqlite3

import dbutil
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import market_data as md
from nse_universe import DEFAULT_WATCHLIST, DISCOVERY_POOL, lookup_stock

logger = logging.getLogger("alpha_sentinel.cache")

BASE_DIR = Path(__file__).resolve().parent
import os
CACHE_DB = Path(os.getenv("ALPHA_DATA_DIR", str(BASE_DIR))) / "price_cache.db"
_lock = threading.Lock()
_status: Dict[str, Any] = {"last_refresh": None, "last_duration_s": None, "last_error": None, "refreshing": False}


def _db() -> sqlite3.Connection:
    conn = dbutil.connect(str(CACHE_DB), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_cache_db() -> None:
    with _lock, _db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS price_cache (
            symbol TEXT PRIMARY KEY, name TEXT, sector TEXT, cap TEXT DEFAULT 'Mid',
            price REAL, prev_close REAL, change_pct REAL, volume REAL, market_cap REAL,
            pe REAL, pb REAL, day_high REAL, day_low REAL, hi_52w REAL, lo_52w REAL, updated_at TEXT)""")
        c.execute("CREATE TABLE IF NOT EXISTS watchlist (symbol TEXT PRIMARY KEY, added_at TEXT)")
        c.execute("""CREATE TABLE IF NOT EXISTS portfolio (
            symbol TEXT NOT NULL, source TEXT NOT NULL DEFAULT 'manual', shares REAL NOT NULL, avg_cost REAL,
            isin TEXT, added_at TEXT, PRIMARY KEY (symbol, source))""")
        cols = [r[1] for r in c.execute("PRAGMA table_info(portfolio)")]
        if "source" not in cols:  # v2 table (symbol PK) -> v3 (symbol, source)
            c.execute("ALTER TABLE portfolio RENAME TO portfolio_v2")
            c.execute("""CREATE TABLE portfolio (
                symbol TEXT NOT NULL, source TEXT NOT NULL DEFAULT 'manual', shares REAL NOT NULL, avg_cost REAL,
                isin TEXT, added_at TEXT, PRIMARY KEY (symbol, source))""")
            c.execute("""INSERT INTO portfolio (symbol, source, shares, avg_cost, isin, added_at)
                         SELECT symbol, 'manual', shares, avg_cost, NULL, added_at FROM portfolio_v2""")
            c.execute("DROP TABLE portfolio_v2")
        if c.execute("SELECT COUNT(*) FROM watchlist").fetchone()[0] == 0:
            now = md.now_ist().isoformat()
            c.executemany("INSERT OR IGNORE INTO watchlist VALUES (?, ?)", [(s, now) for s in DEFAULT_WATCHLIST])
        # renamed tickers in old watchlists
        for old, new in (("TATAMOTORS", "TMPV"), ("GMRINFRA", "GMRAIRPORT")):
            c.execute("UPDATE OR IGNORE watchlist SET symbol=? WHERE symbol=?", (new, old))


# ---------------------------------------------------------------------------
# Watchlist
# ---------------------------------------------------------------------------
def get_watchlist() -> List[str]:
    with _db() as c:
        return [r["symbol"] for r in c.execute("SELECT symbol FROM watchlist ORDER BY added_at, symbol")]


def add_to_watchlist(symbol: str) -> bool:
    s = md.display_symbol(symbol)
    with _lock, _db() as c:
        cur = c.execute("INSERT OR IGNORE INTO watchlist VALUES (?, ?)", (s, md.now_ist().isoformat()))
    if cur.rowcount:
        threading.Thread(target=refresh_prices, args=([s],), daemon=True).start()
    return bool(cur.rowcount)


def remove_from_watchlist(symbol: str) -> bool:
    with _lock, _db() as c:
        return bool(c.execute("DELETE FROM watchlist WHERE symbol=?", (md.display_symbol(symbol),)).rowcount)


# ---------------------------------------------------------------------------
# Portfolio
# ---------------------------------------------------------------------------
def get_holdings() -> List[Dict[str, Any]]:
    with _db() as c:
        return [dict(r) for r in c.execute("SELECT * FROM portfolio ORDER BY added_at, symbol")]


def upsert_holding(symbol: str, shares: float, avg_cost: Optional[float], source: str = "manual",
                   isin: Optional[str] = None, refresh: bool = True) -> None:
    if shares <= 0 or (avg_cost is not None and avg_cost <= 0):
        raise ValueError("shares and average cost must be positive")
    s = md.display_symbol(symbol)
    with _lock, _db() as c:
        c.execute("""INSERT INTO portfolio (symbol, source, shares, avg_cost, isin, added_at) VALUES (?, ?, ?, ?, ?, ?)
                     ON CONFLICT(symbol, source) DO UPDATE SET shares=excluded.shares, avg_cost=excluded.avg_cost,
                     isin=COALESCE(excluded.isin, portfolio.isin)""",
                  (s, source, shares, avg_cost, isin, md.now_ist().isoformat()))
    if refresh:
        threading.Thread(target=refresh_prices, args=([s],), daemon=True).start()


def import_holdings(rows: List[Dict[str, Any]], source: str, mode: str = "replace") -> Dict[str, Any]:
    """Save broker / file rows. 'replace' swaps every holding from that source."""
    good = [r for r in rows if r.get("symbol") and (r.get("shares") or 0) > 0]
    merged: Dict[str, Dict[str, Any]] = {}
    for r in good:  # the same stock can appear twice (e.g. NSE + BSE lots)
        m = merged.setdefault(md.display_symbol(r["symbol"]), {"shares": 0.0, "cost": 0.0, "cost_known": True, "isin": r.get("isin")})
        m["shares"] += float(r["shares"])
        if r.get("avg_cost"):
            m["cost"] += float(r["shares"]) * float(r["avg_cost"])
        else:
            m["cost_known"] = False
    with _lock, _db() as c:
        if mode == "replace":
            c.execute("DELETE FROM portfolio WHERE source=?", (source,))
        now = md.now_ist().isoformat()
        for sym, m in merged.items():
            avg = round(m["cost"] / m["shares"], 4) if m["cost_known"] and m["shares"] else None
            c.execute("""INSERT INTO portfolio (symbol, source, shares, avg_cost, isin, added_at) VALUES (?, ?, ?, ?, ?, ?)
                         ON CONFLICT(symbol, source) DO UPDATE SET shares=excluded.shares, avg_cost=excluded.avg_cost,
                         isin=excluded.isin""", (sym, source, m["shares"], avg, m["isin"], now))
    threading.Thread(target=refresh_prices, args=(list(merged),), daemon=True).start()
    return {"saved": len(merged), "skipped": len(rows) - len(good)}


def delete_holding(symbol: str, source: Optional[str] = None) -> bool:
    with _lock, _db() as c:
        if source:
            q = c.execute("DELETE FROM portfolio WHERE symbol=? AND source=?", (md.display_symbol(symbol), source))
        else:
            q = c.execute("DELETE FROM portfolio WHERE symbol=?", (md.display_symbol(symbol),))
        return bool(q.rowcount)


def clear_portfolio(source: Optional[str] = None) -> int:
    with _lock, _db() as c:
        q = c.execute("DELETE FROM portfolio WHERE source=?", (source,)) if source else c.execute("DELETE FROM portfolio")
        return q.rowcount


# ---------------------------------------------------------------------------
# Price refresh
# ---------------------------------------------------------------------------
def tracked_symbols() -> List[str]:
    return list(dict.fromkeys(get_watchlist() + DISCOVERY_POOL + [h["symbol"] for h in get_holdings()]))


def refresh_prices(symbols: Optional[List[str]] = None) -> int:
    from data_sources import peer_snapshot  # local import avoids a cycle
    symbols = symbols or tracked_symbols()
    if not symbols:
        return 0
    t0 = time.time()
    _status["refreshing"] = True
    try:
        yf_map = {s: md.normalize_symbol(s) for s in symbols}
        bars = md.batch_daily(list(set(yf_map.values())), period="5d")
        # valuation snapshots are cached for 6 h on disk; only missing ones hit Yahoo,
        # fetched in small batches so a cold start does not trip Yahoo's rate limit
        snaps: Dict[str, Any] = {}
        for i in range(0, len(symbols), 8):
            chunk = symbols[i:i + 8]
            snaps.update(md.parallel({s: (lambda s=s: peer_snapshot(s)) for s in chunk}, timeout=60))
        now = md.now_ist().isoformat(timespec="seconds")
        n = 0
        with _lock, _db() as c:
            for s, yfs in yf_map.items():
                b = bars.get(yfs) or []
                if not b:
                    continue
                last, prev = b[-1], (b[-2] if len(b) > 1 else None)
                snap = snaps.get(s) or {}
                meta = lookup_stock(s) or {}
                chg = round((last["close"] - prev["close"]) / prev["close"] * 100, 2) if prev and prev["close"] else None
                c.execute("""INSERT INTO price_cache (symbol, name, sector, cap, price, prev_close, change_pct, volume,
                                 market_cap, pe, pb, day_high, day_low, updated_at)
                             VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                             ON CONFLICT(symbol) DO UPDATE SET name=excluded.name, sector=excluded.sector,
                                 cap=excluded.cap, price=excluded.price, prev_close=excluded.prev_close,
                                 change_pct=excluded.change_pct, volume=excluded.volume,
                                 market_cap=COALESCE(excluded.market_cap, price_cache.market_cap),
                                 pe=COALESCE(excluded.pe, price_cache.pe), pb=COALESCE(excluded.pb, price_cache.pb),
                                 day_high=excluded.day_high, day_low=excluded.day_low, updated_at=excluded.updated_at""",
                          (s, meta.get("name") or snap.get("name") or s, meta.get("sector") or snap.get("sector"),
                           meta.get("cap"), last["close"], prev["close"] if prev else None, chg, last["volume"],
                           snap.get("market_cap"), snap.get("pe"), snap.get("pb"), last["high"], last["low"], now))
                n += 1
        _status.update(last_refresh=now, last_duration_s=round(time.time() - t0, 1), last_error=None)
        logger.info("Screener refresh: %d/%d symbols in %.1fs", n, len(symbols), time.time() - t0)
        return n
    except Exception as e:
        _status["last_error"] = str(e)[:200]
        logger.error("Screener refresh failed: %s", e)
        return 0
    finally:
        _status["refreshing"] = False


_thread: Optional[threading.Thread] = None
_stop = threading.Event()


def _loop() -> None:
    _stop.wait(6)  # let the first stock page load before the screener burst
    while not _stop.is_set():
        refresh_prices()
        interval = 120 if md.market_session()["is_open"] else 300
        _stop.wait(interval)


def start_cache_refresh() -> None:
    global _thread
    init_cache_db()
    if _thread and _thread.is_alive():
        return
    _stop.clear()
    _thread = threading.Thread(target=_loop, daemon=True, name="screener-refresh")
    _thread.start()


def stop_cache_refresh() -> None:
    _stop.set()


def get_cache_status() -> Dict[str, Any]:
    with _db() as c:
        n = c.execute("SELECT COUNT(*) FROM price_cache WHERE price IS NOT NULL").fetchone()[0]
    return {**_status, "cached_stocks": n,
            "refresh_interval_sec": 120 if md.market_session()["is_open"] else 300}


def get_cached_prices(symbols: Optional[List[str]] = None) -> Dict[str, Dict[str, Any]]:
    with _db() as c:
        if symbols:
            q = f"SELECT * FROM price_cache WHERE symbol IN ({','.join('?' * len(symbols))})"
            rows = c.execute(q, symbols).fetchall()
        else:
            rows = c.execute("SELECT * FROM price_cache").fetchall()
    return {r["symbol"]: dict(r) for r in rows}


def _record(r: Dict[str, Any], section: str) -> Dict[str, Any]:
    from data_sources import fmt_inr
    return {
        "symbol": r["symbol"], "name": r.get("name") or r["symbol"], "sector": r.get("sector") or "—",
        "cap": r.get("cap") or "—", "section": section, "price": r.get("price"),
        "change_pct": r.get("change_pct"), "volume": r.get("volume"),
        "market_cap": r.get("market_cap"), "market_cap_str": fmt_inr(r.get("market_cap")) if r.get("market_cap") else "—",
        "pe": round(r["pe"], 1) if r.get("pe") else None, "pb": round(r["pb"], 2) if r.get("pb") else None,
        "day_high": r.get("day_high"), "day_low": r.get("day_low"), "updated_at": r.get("updated_at"),
    }


def get_screener_from_cache() -> Dict[str, Any]:
    wl = get_watchlist()
    disc = [s for s in DISCOVERY_POOL if s not in wl]
    cached = get_cached_prices(wl + disc)
    watch = [_record(cached[s], "watchlist") for s in wl if s in cached and cached[s].get("price")]
    discovery = [_record(cached[s], "discovery") for s in disc if s in cached and cached[s].get("price")]
    discovery.sort(key=lambda x: abs(x.get("change_pct") or 0), reverse=True)
    pending = [s for s in wl + disc if s not in cached]
    return {"watchlist": watch, "discovery": discovery, "pending": pending, "cache_status": get_cache_status()}


def get_portfolio() -> Dict[str, Any]:
    """Holdings merged per symbol across sources, valued at screener-cache prices."""
    holds = get_holdings()
    by_sym: Dict[str, Dict[str, Any]] = {}
    for h in holds:
        m = by_sym.setdefault(h["symbol"], {"shares": 0.0, "cost": 0.0, "cost_known": True, "sources": [], "isin": h.get("isin")})
        m["shares"] += h["shares"]
        m["sources"].append(h["source"])
        if h.get("avg_cost"):
            m["cost"] += h["shares"] * h["avg_cost"]
        else:
            m["cost_known"] = False
    prices = get_cached_prices(list(by_sym)) if by_sym else {}
    positions = []
    for sym, m in by_sym.items():
        p = prices.get(sym, {})
        uni = lookup_stock(sym) or {}
        live, chg = p.get("price"), p.get("change_pct")
        cost = m["cost"] if m["cost_known"] else None
        val = m["shares"] * live if live else None
        day_pnl = (val - val / (1 + chg / 100)) if (val is not None and chg is not None) else None
        positions.append({
            "symbol": sym, "name": p.get("name") or uni.get("name") or sym,
            "sector": uni.get("sector") or p.get("sector") or "Other", "cap": uni.get("cap") or p.get("cap") or "",
            "shares": m["shares"], "avg_cost": round(cost / m["shares"], 2) if cost else None, "live_price": live,
            "day_change_pct": chg, "day_pnl": round(day_pnl, 2) if day_pnl is not None else None,
            "cost": round(cost, 2) if cost is not None else None,
            "current_val": round(val, 2) if val is not None else None,
            "pnl": round(val - cost, 2) if (val is not None and cost is not None) else None,
            "pnl_pct": round((val - cost) / cost * 100, 2) if (val is not None and cost) else None,
            "price_pending": live is None, "sources": sorted(set(m["sources"])), "isin": m["isin"],
            "hi_52w": p.get("hi_52w"), "lo_52w": p.get("lo_52w"),
        })
    val_t = sum(x["current_val"] if x["current_val"] is not None else (x["cost"] or 0) for x in positions)
    cost_t = sum(x["cost"] for x in positions if x["cost"] is not None)
    val_costed = sum(x["current_val"] for x in positions if x["cost"] is not None and x["current_val"] is not None)
    day_t = sum(x["day_pnl"] for x in positions if x["day_pnl"] is not None)
    for pos in positions:
        base = pos["current_val"] if pos["current_val"] is not None else (pos["cost"] or 0)
        pos["weight"] = round(base / val_t * 100, 2) if val_t else None
    positions.sort(key=lambda x: -(x["weight"] or 0))
    sectors: Dict[str, float] = {}
    for x in positions:
        sectors[x["sector"]] = sectors.get(x["sector"], 0) + (x["weight"] or 0)
    top5 = sum(x["weight"] or 0 for x in positions[:5])
    sources: Dict[str, int] = {}
    for h in holds:
        sources[h["source"]] = sources.get(h["source"], 0) + 1
    return {
        "positions": positions, "count": len(positions),
        "total_cost": round(cost_t, 2), "total_value": round(val_t, 2),
        "total_pnl": round(val_costed - cost_t, 2) if cost_t else None,
        "total_pnl_pct": round((val_costed - cost_t) / cost_t * 100, 2) if cost_t else None,
        "day_pnl": round(day_t, 2),
        "day_pnl_pct": round(day_t / (val_t - day_t) * 100, 2) if val_t and val_t != day_t else None,
        "sectors": [{"sector": k, "weight": round(v, 2)} for k, v in sorted(sectors.items(), key=lambda kv: -kv[1])],
        "top5_weight": round(top5, 1), "sources": sources,
        "cost_unknown": [x["symbol"] for x in positions if x["cost"] is None],
        "pending": [x["symbol"] for x in positions if x["price_pending"]],
    }
