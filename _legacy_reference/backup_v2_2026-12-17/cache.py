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
    conn = sqlite3.connect(str(CACHE_DB), timeout=10, check_same_thread=False)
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
            symbol TEXT PRIMARY KEY, shares REAL NOT NULL, avg_cost REAL NOT NULL, added_at TEXT)""")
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
        return [dict(r) for r in c.execute("SELECT * FROM portfolio ORDER BY added_at")]


def upsert_holding(symbol: str, shares: float, avg_cost: float) -> None:
    if shares <= 0 or avg_cost <= 0:
        raise ValueError("shares and average cost must be positive")
    s = md.display_symbol(symbol)
    with _lock, _db() as c:
        c.execute("""INSERT INTO portfolio VALUES (?, ?, ?, ?)
                     ON CONFLICT(symbol) DO UPDATE SET shares=excluded.shares, avg_cost=excluded.avg_cost""",
                  (s, shares, avg_cost, md.now_ist().isoformat()))
    threading.Thread(target=refresh_prices, args=([s],), daemon=True).start()


def delete_holding(symbol: str) -> bool:
    with _lock, _db() as c:
        return bool(c.execute("DELETE FROM portfolio WHERE symbol=?", (md.display_symbol(symbol),)).rowcount)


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
    holds = get_holdings()
    prices = get_cached_prices([h["symbol"] for h in holds]) if holds else {}
    positions, cost_t, val_t = [], 0.0, 0.0
    for h in holds:
        p = prices.get(h["symbol"], {})
        live = p.get("price")
        cost = h["shares"] * h["avg_cost"]
        val = h["shares"] * live if live else None
        cost_t += cost
        val_t += val if val is not None else cost
        positions.append({
            "symbol": h["symbol"], "name": p.get("name") or h["symbol"], "sector": p.get("sector") or "—",
            "shares": h["shares"], "avg_cost": h["avg_cost"], "live_price": live,
            "day_change_pct": p.get("change_pct"), "cost": round(cost, 2),
            "current_val": round(val, 2) if val is not None else None,
            "pnl": round(val - cost, 2) if val is not None else None,
            "pnl_pct": round((val - cost) / cost * 100, 2) if val is not None else None,
            "price_pending": live is None,
        })
    for pos in positions:
        base = pos["current_val"] if pos["current_val"] is not None else pos["cost"]
        pos["weight"] = round(base / val_t * 100, 1) if val_t else None
    return {
        "positions": positions, "total_cost": round(cost_t, 2), "total_value": round(val_t, 2),
        "total_pnl": round(val_t - cost_t, 2), "total_pnl_pct": round((val_t - cost_t) / cost_t * 100, 2) if cost_t else None,
        "count": len(positions),
    }
