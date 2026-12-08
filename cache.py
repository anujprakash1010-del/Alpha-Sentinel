"""Alpha Sentinel — SQLite Price Cache with Background Auto-Refresh.

Provides a 15-minute auto-refreshing price cache for the screener.
Uses yf.download() for fast batch price fetching and yf.Ticker().fast_info
for supplementary valuation data.

Architecture:
  - SQLite table `price_cache` holds latest prices for tracked stocks
  - Background daemon thread refreshes every REFRESH_INTERVAL_SEC (900s = 15 min)
  - On server startup, cache is populated immediately
  - Screener reads from cache — instant response, never stale beyond 15 min
"""
from __future__ import annotations

import logging
import math
import sqlite3
import threading
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
import yfinance as yf

from nse_universe import DEFAULT_WATCHLIST, DISCOVERY_POOL
from data_sources import normalize_symbol, clean_display_symbol

logger = logging.getLogger("alpha_sentinel.cache")

BASE_DIR = Path(__file__).resolve().parent
CACHE_DB = BASE_DIR / "price_cache.db"
REFRESH_INTERVAL_SEC = 900  # 15 minutes
IST = timezone(timedelta(hours=5, minutes=30))

# ---------------------------------------------------------------------------
# Watchlist persistence (SQLite)
# ---------------------------------------------------------------------------
_db_lock = threading.Lock()


def _get_cache_db() -> sqlite3.Connection:
    """Return a connection to the cache database."""
    conn = sqlite3.connect(str(CACHE_DB), timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_cache_db():
    """Create cache tables if they don't exist."""
    with _get_cache_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS price_cache (
                symbol TEXT PRIMARY KEY,
                name TEXT,
                sector TEXT,
                cap TEXT DEFAULT 'Mid',
                price REAL,
                prev_close REAL,
                change_pct REAL,
                volume REAL,
                market_cap REAL,
                pe REAL,
                pb REAL,
                day_high REAL,
                day_low REAL,
                hi_52w REAL,
                lo_52w REAL,
                updated_at TEXT
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS watchlist (
                symbol TEXT PRIMARY KEY,
                added_at TEXT
            )
        """)
        conn.commit()

        # Seed default watchlist if empty
        existing = conn.execute("SELECT COUNT(*) FROM watchlist").fetchone()[0]
        if existing == 0:
            now = datetime.now(IST).isoformat()
            for sym in DEFAULT_WATCHLIST:
                conn.execute(
                    "INSERT OR IGNORE INTO watchlist (symbol, added_at) VALUES (?, ?)",
                    (sym, now)
                )
            conn.commit()
            logger.info("Seeded default watchlist with %d stocks", len(DEFAULT_WATCHLIST))


# ---------------------------------------------------------------------------
# Watchlist CRUD
# ---------------------------------------------------------------------------
def get_watchlist() -> List[str]:
    """Return current user watchlist symbols."""
    with _get_cache_db() as conn:
        rows = conn.execute("SELECT symbol FROM watchlist ORDER BY added_at").fetchall()
        return [r["symbol"] for r in rows]


def add_to_watchlist(symbol: str) -> bool:
    """Add a symbol to the watchlist. Returns True if added."""
    symbol = symbol.strip().upper()
    if symbol.endswith(".NS"):
        symbol = symbol[:-3]
    if symbol.endswith(".BO"):
        symbol = symbol[:-3]
    now = datetime.now(IST).isoformat()
    try:
        with _get_cache_db() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO watchlist (symbol, added_at) VALUES (?, ?)",
                (symbol, now)
            )
            conn.commit()
        return True
    except Exception:
        return False


def remove_from_watchlist(symbol: str) -> bool:
    """Remove a symbol from the watchlist."""
    symbol = symbol.strip().upper()
    try:
        with _get_cache_db() as conn:
            conn.execute("DELETE FROM watchlist WHERE symbol = ?", (symbol,))
            conn.commit()
        return True
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Price Cache Read
# ---------------------------------------------------------------------------
def get_cached_prices(symbols: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    """Read cached price records. If symbols is None, return all cached."""
    with _get_cache_db() as conn:
        if symbols:
            placeholders = ",".join("?" for _ in symbols)
            rows = conn.execute(
                f"SELECT * FROM price_cache WHERE symbol IN ({placeholders})",
                symbols
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM price_cache").fetchall()
        return [dict(r) for r in rows]


def get_cache_status() -> Dict[str, Any]:
    """Return cache metadata: count, last refresh time."""
    with _get_cache_db() as conn:
        count = conn.execute("SELECT COUNT(*) FROM price_cache").fetchone()[0]
        latest = conn.execute(
            "SELECT MAX(updated_at) as latest FROM price_cache"
        ).fetchone()
        latest_ts = latest["latest"] if latest else None
    return {
        "cached_stocks": count,
        "last_refresh": latest_ts,
        "refresh_interval_sec": REFRESH_INTERVAL_SEC,
    }


# ---------------------------------------------------------------------------
# Batch Price Refresh (called by background thread)
# ---------------------------------------------------------------------------
def _safe_float(val: Any, default: Optional[float] = None) -> Optional[float]:
    """Safely convert to float."""
    if val is None:
        return default
    try:
        f = float(val)
        return default if (math.isnan(f) or math.isinf(f)) else f
    except (TypeError, ValueError):
        return default


def refresh_prices(symbols: List[str]):
    """Batch-fetch latest prices for a list of symbols and update cache.

    Uses yf.download() for fast batch OHLCV, then yf.Ticker().fast_info
    for supplementary data (P/E, market cap etc.).
    """
    if not symbols:
        return

    logger.info("Refreshing prices for %d stocks...", len(symbols))
    t0 = time.time()

    # 1. Batch download latest closing prices
    sym_to_yf = {s: normalize_symbol(s) for s in symbols}
    yf_to_sym = {v: k for k, v in sym_to_yf.items()}
    yf_symbols = list(set(sym_to_yf.values()))
    try:
        df = yf.download(yf_symbols, period="5d", progress=False, threads=True)
    except Exception as e:
        logger.error("Batch download failed: %s", e)
        df = None

    now = datetime.now(IST).isoformat()

    # Parse batch results
    price_map: Dict[str, Dict[str, Any]] = {}
    if df is not None and not df.empty:
        try:
            close_df = df["Close"]
            volume_df = df["Volume"]
            high_df = df["High"]
            low_df = df["Low"]

            for yf_sym in yf_symbols:
                clean_sym = yf_to_sym.get(yf_sym, clean_display_symbol(yf_sym))
                try:
                    if isinstance(close_df, pd.Series):
                        # Single stock case
                        last_close = float(close_df.iloc[-1]) if not close_df.empty else None
                        prev_close = float(close_df.iloc[-2]) if len(close_df) > 1 else last_close
                        vol = float(volume_df.iloc[-1]) if not volume_df.empty else 0
                        dh = float(high_df.iloc[-1]) if not high_df.empty else last_close
                        dl = float(low_df.iloc[-1]) if not low_df.empty else last_close
                    else:
                        col = yf_sym
                        if col not in close_df.columns:
                            continue
                        series = close_df[col].dropna()
                        if series.empty:
                            continue
                        last_close = float(series.iloc[-1])
                        prev_close = float(series.iloc[-2]) if len(series) > 1 else last_close
                        vol_series = volume_df[col].dropna()
                        vol = float(vol_series.iloc[-1]) if not vol_series.empty else 0
                        h_series = high_df[col].dropna()
                        dh = float(h_series.iloc[-1]) if not h_series.empty else last_close
                        l_series = low_df[col].dropna()
                        dl = float(l_series.iloc[-1]) if not l_series.empty else last_close

                    if last_close and not math.isnan(last_close):
                        chg_pct = round((last_close - prev_close) / prev_close * 100, 2) if prev_close and prev_close > 0 else 0.0
                        price_map[clean_sym] = {
                            "price": round(last_close, 2),
                            "prev_close": round(prev_close, 2),
                            "change_pct": chg_pct,
                            "volume": vol,
                            "day_high": round(dh, 2) if dh else None,
                            "day_low": round(dl, 2) if dl else None,
                        }
                except Exception:
                    continue
        except Exception as e:
            logger.error("Error parsing batch data: %s", e)

    # 2. Fetch supplementary info (P/E, market cap, 52w range) per stock
    #    Use fast_info where possible — much faster than .info
    for sym in symbols:
        mapped_yf_sym = sym_to_yf.get(sym, f"{sym}.NS")
        if sym not in price_map:
            # Try individual fetch as fallback
            try:
                tk = yf.Ticker(mapped_yf_sym)
                info = tk.info or {}
                live = _safe_float(info.get("currentPrice")) or _safe_float(info.get("regularMarketPrice"))
                prev = _safe_float(info.get("previousClose"))
                if live:
                    chg = round((live - prev) / prev * 100, 2) if prev and prev > 0 else 0.0
                    price_map[sym] = {
                        "price": round(live, 2),
                        "prev_close": round(prev, 2) if prev else live,
                        "change_pct": chg,
                        "volume": _safe_float(info.get("volume"), 0),
                        "day_high": _safe_float(info.get("dayHigh")),
                        "day_low": _safe_float(info.get("dayLow")),
                        "market_cap": _safe_float(info.get("marketCap")),
                        "pe": _safe_float(info.get("trailingPE")),
                        "pb": _safe_float(info.get("priceToBook")),
                        "hi_52w": _safe_float(info.get("fiftyTwoWeekHigh")),
                        "lo_52w": _safe_float(info.get("fiftyTwoWeekLow")),
                    }
            except Exception:
                continue

        # Augment with fast_info or info for valuation data
        entry = price_map.get(sym, {})
        if "market_cap" not in entry or entry.get("market_cap") is None:
            try:
                tk = yf.Ticker(mapped_yf_sym)
                fi = tk.fast_info
                entry["market_cap"] = _safe_float(getattr(fi, "market_cap", None))
                entry["hi_52w"] = _safe_float(getattr(fi, "year_high", None))
                entry["lo_52w"] = _safe_float(getattr(fi, "year_low", None))
                # fast_info doesn't have P/E, so try info selectively
                if entry.get("pe") is None:
                    info = tk.info or {}
                    entry["pe"] = _safe_float(info.get("trailingPE"))
                    entry["pb"] = _safe_float(info.get("priceToBook"))
                price_map[sym] = entry
            except Exception:
                pass

    # 3. Write to SQLite cache
    from nse_universe import lookup_stock
    with _db_lock:
        with _get_cache_db() as conn:
            for sym, data in price_map.items():
                stock_info = lookup_stock(sym)
                name = stock_info["name"] if stock_info else sym
                sector = stock_info["sector"] if stock_info else "Unknown"
                cap = stock_info["cap"] if stock_info else "Mid"

                conn.execute("""
                    INSERT INTO price_cache (
                        symbol, name, sector, cap,
                        price, prev_close, change_pct, volume,
                        market_cap, pe, pb,
                        day_high, day_low, hi_52w, lo_52w,
                        updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(symbol) DO UPDATE SET
                        price=excluded.price,
                        prev_close=excluded.prev_close,
                        change_pct=excluded.change_pct,
                        volume=excluded.volume,
                        market_cap=COALESCE(excluded.market_cap, price_cache.market_cap),
                        pe=COALESCE(excluded.pe, price_cache.pe),
                        pb=COALESCE(excluded.pb, price_cache.pb),
                        day_high=excluded.day_high,
                        day_low=excluded.day_low,
                        hi_52w=COALESCE(excluded.hi_52w, price_cache.hi_52w),
                        lo_52w=COALESCE(excluded.lo_52w, price_cache.lo_52w),
                        updated_at=excluded.updated_at
                """, (
                    sym, name, sector, cap,
                    data.get("price"), data.get("prev_close"), data.get("change_pct"), data.get("volume"),
                    data.get("market_cap"), data.get("pe"), data.get("pb"),
                    data.get("day_high"), data.get("day_low"), data.get("hi_52w"), data.get("lo_52w"),
                    now,
                ))
            conn.commit()

    elapsed = time.time() - t0
    logger.info("Price refresh complete: %d stocks in %.1fs", len(price_map), elapsed)


# ---------------------------------------------------------------------------
# Background Refresh Thread
# ---------------------------------------------------------------------------
_refresh_thread: Optional[threading.Thread] = None
_stop_event = threading.Event()


def _refresh_loop():
    """Background thread: refresh cache every REFRESH_INTERVAL_SEC."""
    logger.info("Background price refresh thread started (interval=%ds)", REFRESH_INTERVAL_SEC)
    while not _stop_event.is_set():
        try:
            # Build the list: watchlist + discovery pool
            watchlist = get_watchlist()
            all_symbols = list(dict.fromkeys(watchlist + DISCOVERY_POOL))  # deduplicate, preserve order
            refresh_prices(all_symbols)
        except Exception as e:
            logger.error("Refresh cycle error: %s", e)

        # Sleep in small increments so we can respond to stop quickly
        for _ in range(REFRESH_INTERVAL_SEC):
            if _stop_event.is_set():
                break
            time.sleep(1)

    logger.info("Background price refresh thread stopped.")


def start_cache_refresh():
    """Start the background cache refresh daemon thread."""
    global _refresh_thread
    if _refresh_thread and _refresh_thread.is_alive():
        logger.info("Refresh thread already running.")
        return

    init_cache_db()
    _stop_event.clear()
    _refresh_thread = threading.Thread(target=_refresh_loop, daemon=True, name="price-cache-refresh")
    _refresh_thread.start()
    logger.info("Cache refresh daemon started.")


def stop_cache_refresh():
    """Signal the background thread to stop."""
    _stop_event.set()
    if _refresh_thread:
        _refresh_thread.join(timeout=5)


# ---------------------------------------------------------------------------
# Screener Data from Cache
# ---------------------------------------------------------------------------
def get_screener_from_cache() -> Dict[str, Any]:
    """Build screener data from cached prices.

    Returns two sections:
      - watchlist: user's tracked stocks (up to 20)
      - discovery: algorithmically selected stocks (up to 30)
    """
    watchlist_syms = get_watchlist()
    discovery_syms = [s for s in DISCOVERY_POOL if s not in watchlist_syms]

    all_syms = list(dict.fromkeys(watchlist_syms + discovery_syms))
    cached = get_cached_prices(all_syms)
    cached_map = {r["symbol"]: r for r in cached}

    def _format_stock(sym: str, section: str) -> Optional[Dict[str, Any]]:
        data = cached_map.get(sym)
        if not data or data.get("price") is None:
            return None

        price = data["price"]
        mcap = data.get("market_cap")
        mcap_str = "—"
        if mcap:
            if mcap >= 1e12:
                mcap_str = f"₹{mcap / 1e12:.2f}T"
            elif mcap >= 1e9:
                mcap_str = f"₹{mcap / 1e9:.1f}B"
            elif mcap >= 1e7:
                mcap_str = f"₹{mcap / 1e7:.0f}Cr"

        vol = data.get("volume", 0) or 0
        if vol >= 1e6:
            vol_str = f"{vol / 1e6:.1f}M"
        elif vol >= 1e3:
            vol_str = f"{vol / 1e3:.0f}K"
        else:
            vol_str = str(int(vol))

        chg = data.get("change_pct", 0) or 0
        return {
            "symbol": sym,
            "name": data.get("name", sym),
            "sector": data.get("sector", "Unknown"),
            "cap": data.get("cap", "Mid"),
            "section": section,
            "price": round(price, 2),
            "change_pct": round(chg, 2),
            "volume_str": vol_str,
            "market_cap_str": mcap_str,
            "pe": round(data["pe"], 1) if data.get("pe") else None,
            "pb": round(data["pb"], 1) if data.get("pb") else None,
            "day_high": data.get("day_high"),
            "day_low": data.get("day_low"),
            "hi_52w": data.get("hi_52w"),
            "lo_52w": data.get("lo_52w"),
            "trend": "+" if chg > 0 else ("-" if chg < 0 else "="),
            "updated_at": data.get("updated_at"),
        }

    watchlist_records = []
    for sym in watchlist_syms:
        rec = _format_stock(sym, "watchlist")
        if rec:
            watchlist_records.append(rec)

    # Sort discovery by absolute change_pct descending (top movers)
    discovery_records = []
    for sym in discovery_syms:
        rec = _format_stock(sym, "discovery")
        if rec:
            discovery_records.append(rec)
    discovery_records.sort(key=lambda x: abs(x.get("change_pct", 0)), reverse=True)

    status = get_cache_status()
    return {
        "watchlist": watchlist_records,
        "discovery": discovery_records[:30],
        "cache_status": status,
    }
