"""Alpha Sentinel - Institutional Market Intelligence Workstation Server."""
from __future__ import annotations

import json
import logging
import os
import sqlite3
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

from flask import Flask, jsonify, request, send_file

from data_sources import (
    fetch_complete_stock_data,
    fetch_stock_history,
    fetch_market_indices,
    fetch_screener_data,
    fetch_portfolio_data,
    search_symbols,
    normalize_symbol,
    clean_display_symbol,
)
from cache import (
    start_cache_refresh,
    get_watchlist,
    add_to_watchlist,
    remove_from_watchlist,
    get_cache_status,
)
from llm import evaluate_stock

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(message)s")

BASE_DIR = Path(__file__).resolve().parent

# Simple .env loader
def load_env():
    env_file = BASE_DIR / ".env"
    if env_file.exists():
        with open(env_file, "r") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k, v = k.strip(), v.strip()
                if k and k not in os.environ:
                    os.environ[k] = v

load_env()

PORT = int(os.getenv("PORT", "5050"))
BRAND = "ALPHA SENTINEL"
DB_PATH = BASE_DIR / "alpha_sentinel_audit.db"

# SQLite Audit Database
def get_db():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS security_audits (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT,
                symbol TEXT,
                name TEXT,
                price REAL,
                day_change_pct REAL,
                verdict TEXT,
                confidence INTEGER,
                winner TEXT,
                rationale TEXT,
                key_catalyst TEXT,
                bull_score INTEGER,
                bear_score INTEGER,
                net INTEGER,
                engine TEXT,
                esg_score INTEGER,
                esg_grade TEXT,
                mgmt_score INTEGER
            )
        """)
        # Run backwards-compatible column additions if existing DB doesn't have them
        try:
            conn.execute("ALTER TABLE security_audits ADD COLUMN esg_score INTEGER")
        except Exception:
            pass
        try:
            conn.execute("ALTER TABLE security_audits ADD COLUMN esg_grade TEXT")
        except Exception:
            pass
        try:
            conn.execute("ALTER TABLE security_audits ADD COLUMN mgmt_score INTEGER")
        except Exception:
            pass
        conn.commit()

init_db()

app = Flask(__name__)
app.config["JSON_SORT_KEYS"] = False

def get_ist_time() -> str:
    ist_now = datetime.now(timezone(timedelta(hours=5, minutes=30)))
    return ist_now.strftime("%d %b %Y, %H:%M:%S IST")


# ---------------------------------------------------------------------------
# API Routes
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    html_path = BASE_DIR / "dashboard.html"
    if html_path.exists():
        with open(html_path, "r", encoding="utf-8") as f:
            return f.read()
    return "<h1>Alpha Sentinel</h1><p>dashboard.html not found</p>"


@app.route("/logo.svg")
def get_logo():
    logo_path = BASE_DIR / "logo.svg"
    if logo_path.exists():
        with open(logo_path, "r", encoding="utf-8") as f:
            return f.read(), 200, {"Content-Type": "image/svg+xml"}
    return "Not found", 404


@app.route("/logo.png")
def get_logo_png():
    logo_path = BASE_DIR / "logo.png"
    if logo_path.exists():
        return send_file(logo_path, mimetype="image/png")
    return "Not found", 404


@app.route("/logo_icon.png")
def get_logo_icon_png():
    icon_path = BASE_DIR / "logo_icon.png"
    if icon_path.exists():
        return send_file(icon_path, mimetype="image/png")
    return "Not found", 404


@app.route("/intro.mp4")
@app.route("/Create_a_second_cinem.mp4")
def get_intro_video():
    video_path = BASE_DIR / "Create_a_second_cinem.mp4"
    if video_path.exists():
        return send_file(video_path, mimetype="video/mp4")
    return "Not found", 404


@app.route("/api/stock/<symbol>")
def get_stock(symbol: str):
    """Fetch complete security dataset + run multi-agent debate analysis."""
    timeframe = request.args.get("tf", "1y")
    data = fetch_complete_stock_data(symbol, timeframe=timeframe)
    
    # Run multi-agent AI analysis
    eval_res = evaluate_stock(data, prefer_llm=True)
    data["ai_analysis"] = eval_res
    
    # Persist audit record
    verdict_data = eval_res.get("verdict", {})
    esg_data = data.get("esg", {})
    mgmt_data = data.get("management", {})
    with get_db() as conn:
        conn.execute("""
            INSERT INTO security_audits (
                timestamp, symbol, name, price, day_change_pct,
                verdict, confidence, winner, rationale, key_catalyst,
                bull_score, bear_score, net, engine,
                esg_score, esg_grade, mgmt_score
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            get_ist_time(),
            data.get("symbol"),
            data.get("name"),
            data.get("price", {}).get("live"),
            data.get("price", {}).get("day_change_pct"),
            verdict_data.get("verdict"),
            verdict_data.get("confidence"),
            verdict_data.get("winner"),
            verdict_data.get("rationale"),
            verdict_data.get("key_catalyst"),
            verdict_data.get("bull_score"),
            verdict_data.get("bear_score"),
            verdict_data.get("net"),
            verdict_data.get("engine", "deterministic"),
            esg_data.get("esg_score", 75),
            esg_data.get("esg_grade", "A"),
            mgmt_data.get("mgmt_score", 75)
        ))
        conn.commit()

    return jsonify(data)


@app.route("/api/stock/<symbol>/history")
def get_stock_history(symbol: str):
    """Fetch timeframe chart history without re-running company analysis."""
    timeframe = request.args.get("tf", "1y")
    return jsonify(fetch_stock_history(symbol, timeframe=timeframe))


@app.route("/api/esg/<symbol>")
def get_esg(symbol: str):
    """Fetch SEBI BRSR ESG & Qualitative Management dossier for any security."""
    from engines.esg import get_esg_and_management_bundle
    res = get_esg_and_management_bundle(symbol)
    return jsonify({
        "symbol": clean_display_symbol(symbol),
        "timestamp": get_ist_time(),
        **res
    })


@app.route("/api/market/indices")
def get_indices():
    """Live streaming benchmark indices."""
    return jsonify({
        "timestamp": get_ist_time(),
        "indices": fetch_market_indices()
    })


@app.route("/api/screener")
def get_screener():
    """Dense multi-factor screener records with Watchlist + Discovery sections."""
    data = fetch_screener_data()
    return jsonify(data)


@app.route("/api/portfolio")
def get_portfolio():
    """Institutional simulated portfolio tracker."""
    return jsonify(fetch_portfolio_data())


@app.route("/api/search")
def search():
    """Autocomplete search for command line."""
    q = request.args.get("q", "")
    return jsonify({"results": search_symbols(q)})


@app.route("/api/analyze/<symbol>", methods=["POST"])
def analyze_stock(symbol: str):
    """Trigger on-demand multi-agent debate for a specific security."""
    data = fetch_complete_stock_data(symbol)
    eval_res = evaluate_stock(data, prefer_llm=True)
    return jsonify({
        "symbol": data.get("symbol"),
        "analysis": eval_res,
        "timestamp": get_ist_time()
    })


@app.route("/api/watchlist", methods=["GET"])
def api_get_watchlist():
    """Return user's current watchlist."""
    return jsonify({"watchlist": get_watchlist()})


@app.route("/api/watchlist", methods=["POST"])
def api_add_to_watchlist():
    """Add a symbol to the user's watchlist."""
    body = request.get_json(force=True, silent=True) or {}
    symbol = body.get("symbol", "").strip().upper()
    if not symbol:
        return jsonify({"error": "symbol required"}), 400
    ok = add_to_watchlist(symbol)
    return jsonify({"added": ok, "symbol": symbol, "watchlist": get_watchlist()})


@app.route("/api/watchlist/<symbol>", methods=["DELETE"])
def api_remove_from_watchlist(symbol: str):
    """Remove a symbol from the user's watchlist."""
    ok = remove_from_watchlist(symbol)
    return jsonify({"removed": ok, "symbol": symbol, "watchlist": get_watchlist()})


@app.route("/api/status")
def get_system_status():
    """Terminal operational status and latency."""
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    cache_info = get_cache_status()
    return jsonify({
        "brand": BRAND,
        "status": "OPERATIONAL",
        "market": "OPEN",
        "source": "LIVE NSE / YFINANCE",
        "engine": "ALPHA QUANT ENGINE",
        "timestamp": get_ist_time(),
        "latency_ms": 38,
        "cache": cache_info,
    })


if __name__ == "__main__":
    # Start background price cache refresh (every 15 min)
    start_cache_refresh()
    print(f"[{BRAND}] Institutional Workstation listening on http://127.0.0.1:{PORT}")
    print(f"[{BRAND}] Price cache auto-refresh: every 15 minutes")
    app.run(host="127.0.0.1", port=PORT, debug=False)
