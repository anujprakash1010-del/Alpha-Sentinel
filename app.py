"""Alpha Sentinel - local research workstation server.

Run:  python3 app.py   ->  http://127.0.0.1:5050
"""
from __future__ import annotations

import gzip
import json
import logging
import os
import sqlite3

import dbutil
import threading
import time
from pathlib import Path
from typing import Any, Dict

from flask import Flask, Response, jsonify, redirect, request, send_from_directory

BASE_DIR = Path(__file__).resolve().parent


def load_env() -> None:
    env_file = BASE_DIR / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k, v = k.strip(), v.strip().strip('"').strip("'")
        if k and k not in os.environ:
            os.environ[k] = v


load_env()
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(message)s")
logging.getLogger("yfinance").setLevel(logging.CRITICAL)
logger = logging.getLogger("alpha_sentinel")

import market_data as md  # noqa: E402
import brokers  # noqa: E402
from cache import (add_to_watchlist, clear_portfolio, delete_holding, get_cache_status, get_portfolio,  # noqa: E402
                   get_screener_from_cache, get_watchlist, import_holdings, init_cache_db, refresh_prices,
                   remove_from_watchlist, start_cache_refresh, upsert_holding)
from data_sources import (SymbolNotFound, fetch_complete_stock_data, fetch_market_indices,  # noqa: E402
                          fetch_peers, fetch_statements, fetch_stock_history, search_symbols)
from engines.esg import get_esg_and_management_bundle  # noqa: E402
from llm import evaluate_stock, llm_status  # noqa: E402
import ipo  # noqa: E402
import backtest  # noqa: E402
from nse_universe import lookup_stock  # noqa: E402
import macro  # noqa: E402

PORT = int(os.getenv("PORT", "5050"))
DATA_DIR = Path(os.getenv("ALPHA_DATA_DIR", str(BASE_DIR)))
DB_PATH = DATA_DIR / "alpha_sentinel_audit.db"
STARTED = time.time()

app = Flask(__name__, static_folder=str(BASE_DIR / "static"), static_url_path="/static")
app.json.sort_keys = False
app.config["MAX_CONTENT_LENGTH"] = 6 * 1024 * 1024  # holdings uploads


# ---------------------------------------------------------------------------
# Audit database
# ---------------------------------------------------------------------------
def get_db() -> sqlite3.Connection:
    conn = dbutil.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_db() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS security_audits (
            id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp TEXT, symbol TEXT, name TEXT, price REAL,
            day_change_pct REAL, verdict TEXT, confidence INTEGER, winner TEXT, rationale TEXT,
            key_catalyst TEXT, bull_score INTEGER, bear_score INTEGER, net INTEGER, engine TEXT)""")
        cols = {r[1] for r in conn.execute("PRAGMA table_info(security_audits)")}
        for col, typ in (("esg_score", "INTEGER"), ("esg_grade", "TEXT"), ("mgmt_score", "INTEGER"),
                         ("ts_iso", "TEXT"), ("gate_status", "TEXT"), ("data_coverage", "REAL"),
                         ("composite", "INTEGER"), ("agent_scores", "TEXT"), ("inputs", "TEXT")):
            if col not in cols:
                conn.execute(f"ALTER TABLE security_audits ADD COLUMN {col} {typ}")


init_db()
init_cache_db()


def log_audit(data: Dict[str, Any], analysis: Dict[str, Any]) -> None:
    v = analysis["verdict"]
    t = data.get("technicals", {})
    inputs = {
        "rsi14": t.get("rsi14"), "rvol": t.get("rvol"), "trend": t.get("trend"),
        "pos_52w": data.get("range_52w", {}).get("position_pct"), "ret_3m": t.get("ret_3m"),
        "pe": data.get("valuation", {}).get("pe"), "roe": data.get("ratios", {}).get("roe"),
        "eps_growth": data.get("ratios", {}).get("eps_growth"),
        "upside_pct": data.get("analyst", {}).get("upside_pct"),
        "pledge_pct": data.get("governance", {}).get("pledge_pct"),
        "data_gaps": data.get("data_gaps"),
    }
    now = md.now_ist()
    try:
        with get_db() as conn:
            conn.execute("""INSERT INTO security_audits (timestamp, ts_iso, symbol, name, price, day_change_pct,
                verdict, confidence, winner, rationale, key_catalyst, bull_score, bear_score, net, engine,
                esg_score, esg_grade, mgmt_score, gate_status, data_coverage, composite, agent_scores, inputs)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", (
                now.strftime("%d %b %Y, %H:%M:%S IST"), now.isoformat(timespec="seconds"),
                data.get("symbol"), data.get("name"), data["price"].get("live"), data["price"].get("day_change_pct"),
                v["verdict"], v["confidence"], v["winner"], v["rationale"], v["key_catalyst"],
                v["bull_score"], v["bear_score"], v["net"], v["engine"],
                data.get("esg", {}).get("esg_score"), data.get("esg", {}).get("esg_grade"),
                data.get("management", {}).get("mgmt_score"), v["gate"]["status"], v["data_coverage"],
                v["composite"], json.dumps({k: s["score"] for k, s in analysis["scores"].items()}),
                json.dumps(inputs, default=str)))
    except sqlite3.Error as e:
        logger.error("audit insert failed: %s", e)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def not_found(msg: str):
    return jsonify({"error": "not_found", "message": msg}), 404


@app.errorhandler(Exception)
def handle_error(e):
    from werkzeug.exceptions import HTTPException
    if isinstance(e, HTTPException):
        return jsonify({"error": e.name, "message": e.description}), e.code
    logger.exception("Unhandled error")
    return jsonify({"error": "server_error", "message": str(e)[:300]}), 500


@app.after_request
def compress(resp: Response):
    resp.headers["X-Response-Time-ms"] = str(round((time.time() - request.environ.get("t0", time.time())) * 1000))
    if (resp.status_code < 300 and resp.mimetype in ("application/json", "text/html", "text/css", "application/javascript", "text/javascript")
            and "gzip" in request.headers.get("Accept-Encoding", "") and not resp.direct_passthrough):
        data = resp.get_data()
        if len(data) > 1400:
            resp.set_data(gzip.compress(data, 5))
            resp.headers["Content-Encoding"] = "gzip"
            resp.headers["Vary"] = "Accept-Encoding"
    if request.path.startswith("/static/vendor/"):
        resp.headers["Cache-Control"] = "public, max-age=604800"
    return resp


@app.before_request
def stamp():
    request.environ["t0"] = time.time()


# ---------------------------------------------------------------------------
# Pages and assets
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    return send_from_directory(BASE_DIR, "dashboard.html")


@app.route("/<path:name>.<ext>")
def root_assets(name: str, ext: str):
    if ext in ("svg", "png", "ico", "mp4") and "/" not in name:
        return send_from_directory(BASE_DIR, f"{name}.{ext}")
    return not_found("asset not found")


# ---------------------------------------------------------------------------
# Stock research
# ---------------------------------------------------------------------------
@app.route("/api/stock/<symbol>")
def get_stock(symbol: str):
    tf = request.args.get("tf", "1y")
    try:
        data = fetch_complete_stock_data(symbol, timeframe=tf)
    except SymbolNotFound as e:
        return not_found(str(e))
    except ValueError as e:
        return jsonify({"error": "bad_symbol", "message": str(e)}), 400
    analysis = evaluate_stock(data, prefer_llm=True)
    data["ai_analysis"] = analysis
    threading.Thread(target=log_audit, args=(data, analysis), daemon=True).start()
    return jsonify(data)


@app.route("/api/stock/<symbol>/quote")
def get_quote(symbol: str):
    q = md.get_quote(md.normalize_symbol(symbol))
    if not q:
        return not_found(f"No quote for {symbol}")
    return jsonify({"symbol": md.display_symbol(symbol), **q, "session": md.market_session()})


@app.route("/api/stock/<symbol>/history")
def get_history(symbol: str):
    try:
        return jsonify(fetch_stock_history(symbol, request.args.get("tf", "1y")))
    except SymbolNotFound as e:
        return not_found(str(e))


@app.route("/api/stock/<symbol>/financials")
def get_financials(symbol: str):
    try:
        return jsonify(fetch_statements(symbol))
    except SymbolNotFound as e:
        return not_found(str(e))


@app.route("/api/stock/<symbol>/peers")
def get_peers(symbol: str):
    extra = [s.strip() for s in request.args.get("add", "").split(",") if s.strip()][:6]
    try:
        return jsonify(fetch_peers(symbol, extra=extra or None))
    except SymbolNotFound as e:
        return not_found(str(e))


@app.route("/api/esg/<symbol>")
def get_esg(symbol: str):
    yf_sym = md.normalize_symbol(symbol)
    return jsonify(get_esg_and_management_bundle(md.display_symbol(yf_sym), yahoo_esg=md.get_sustainability(yf_sym)))


@app.route("/api/analyze/<symbol>", methods=["POST"])
def analyze(symbol: str):
    try:
        data = fetch_complete_stock_data(symbol)
    except SymbolNotFound as e:
        return not_found(str(e))
    return jsonify({"symbol": data["symbol"], "analysis": evaluate_stock(data), "as_of": md.now_ist().isoformat()})


# ---------------------------------------------------------------------------
# Markets, search, screener, watchlist, portfolio, audit
# ---------------------------------------------------------------------------
@app.route("/api/market/indices")
def indices():
    return jsonify({"as_of": md.now_ist().isoformat(timespec="seconds"), "session": md.market_session(),
                    "indices": fetch_market_indices()})


@app.route("/api/market/intro")
def market_intro():
    """Last ~90 NIFTY 50 sessions for the intro animation (cached, fails soft)."""
    try:
        bars = md.get_history("^NSEI", "6m")[-90:]
        series = [{"o": b["open"], "h": b["high"], "l": b["low"], "c": b["close"]} for b in bars
                  if all(b.get(k) is not None for k in ("open", "high", "low", "close"))]
    except Exception:  # noqa: BLE001 - the intro has its own fallback
        series = []
    idx = {i["name"]: i for i in (fetch_market_indices() or [])}
    n = idx.get("NIFTY 50", {})
    return jsonify({"name": "NIFTY 50", "series": series, "last": n.get("price"), "change_pct": n.get("change_pct")})


@app.route("/api/macro")
def macro_view():
    snap = macro.snapshot()
    if not snap:
        return jsonify({"available": False, "policy": macro.POLICY})
    return jsonify({"available": True, **snap, "sensitivity": macro.SENSITIVITY, "factor_text": macro.FACTOR_TEXT})


@app.route("/api/config")
def client_config():
    """Non-secret settings the browser needs (the Google client ID is public by design)."""
    return jsonify({"google_client_id": os.getenv("GOOGLE_CLIENT_ID", "").strip() or None})


@app.route("/api/ipo")
def ipo_list():
    data = ipo.list_ipos()
    regime = ((macro.snapshot() or {}).get("regime") or {}).get("state")
    items = data.get("items") or []
    live = [it for it in items if it.get("slug") and (it.get("status") or "").lower() in ("open", "upcoming", "closed")][:16]
    details = md.parallel({it["slug"]: (lambda sl=it["slug"]: ipo.detail(sl)) for it in live}, timeout=25) if live else {}
    kept = []
    for it in items:
        det = details.get(it.get("slug")) if it.get("slug") else None
        det = det if det and det.get("available") else None
        # Indian exchanges only: drop anything whose offer page lists neither NSE nor BSE
        venue = (det or {}).get("listing_on") or ""
        if venue and not any(x in venue.upper() for x in ("NSE", "BSE")):
            continue
        it["listing_on"] = venue or None
        kept.append(it)
        it["assessment"] = ipo.assess(it, det, regime)
        if det:
            it["kpis"] = {k: det.get(k) for k in ("issue_size_cr", "lot", "eps", "ronw", "pat_margin", "ofs_only", "listing_date")}
    data["items"] = kept
    data["regime"] = regime
    return jsonify(data)


@app.route("/api/ipo/<slug>")
def ipo_detail(slug: str):
    det = ipo.detail(slug)
    if not det.get("available"):
        return jsonify(det), 502
    lst = ipo.list_ipos()
    item = next((it for it in lst.get("items") or [] if it.get("slug") == slug), {"name": det.get("name"), "board": "Mainboard"})
    regime = ((macro.snapshot() or {}).get("regime") or {}).get("state")
    return jsonify({**det, "item": item, "assessment": ipo.assess(item, det, regime), "regime": regime})


@app.route("/api/backtest/run", methods=["POST"])
def backtest_run():
    limit = request.args.get("limit", type=int)
    return jsonify(backtest.start_background(limit=limit))


@app.route("/api/backtest/status")
def backtest_status():
    return jsonify(backtest.status())


@app.route("/api/backtest/results")
def backtest_results():
    r = backtest.results()
    if r is None:
        return jsonify({"available": False, **backtest.status()})
    return jsonify({"available": True, **r})


@app.route("/api/search")
def search():
    return jsonify({"results": search_symbols(request.args.get("q", ""))})


@app.route("/api/screener")
def screener():
    return jsonify(get_screener_from_cache())


@app.route("/api/watchlist", methods=["GET"])
def watchlist_get():
    wl = get_watchlist()
    names = {}
    for sym in wl:
        u = lookup_stock(sym)
        if u:
            names[sym] = u.get("name")
    return jsonify({"watchlist": wl, "names": names})


@app.route("/api/watchlist", methods=["POST"])
def watchlist_add():
    body = request.get_json(silent=True) or {}
    s = str(body.get("symbol", "")).strip().upper()
    if not s:
        return jsonify({"error": "symbol required"}), 400
    return jsonify({"added": add_to_watchlist(s), "symbol": s, "watchlist": get_watchlist()})


@app.route("/api/watchlist/<symbol>", methods=["DELETE"])
def watchlist_del(symbol: str):
    return jsonify({"removed": remove_from_watchlist(symbol), "watchlist": get_watchlist()})


def latest_verdicts(symbols) -> Dict[str, Dict[str, Any]]:
    if not symbols:
        return {}
    q = f"""SELECT a.symbol, a.verdict, a.confidence, a.net, a.timestamp FROM security_audits a
            JOIN (SELECT symbol, MAX(id) mid FROM security_audits WHERE symbol IN ({','.join('?' * len(symbols))})
                  GROUP BY symbol) b ON a.id = b.mid"""
    with get_db() as conn:
        return {r["symbol"]: dict(r) for r in conn.execute(q, list(symbols))}


def portfolio_payload() -> Dict[str, Any]:
    p = get_portfolio()
    v = latest_verdicts([x["symbol"] for x in p["positions"]])
    mix: Dict[str, float] = {}
    for x in p["positions"]:
        x["verdict"] = v.get(x["symbol"])
        key = x["verdict"]["verdict"] if x["verdict"] else "Not analysed"
        mix[key] = round(mix.get(key, 0) + (x["weight"] or 0), 2)
    p["verdict_mix"] = mix
    p["brokers"] = brokers.status()
    return p


@app.route("/api/portfolio", methods=["GET"])
def portfolio_get():
    return jsonify(portfolio_payload())


@app.route("/api/portfolio", methods=["POST"])
def portfolio_add():
    b = request.get_json(silent=True) or {}
    try:
        sym = str(b.get("symbol", "")).strip().upper()
        if not sym:
            raise ValueError("symbol required")
        upsert_holding(sym, float(b.get("shares", 0)), float(b.get("avg_cost", 0)))
    except (ValueError, TypeError) as e:
        return jsonify({"error": "bad_input", "message": str(e)}), 400
    return jsonify(portfolio_payload())


@app.route("/api/portfolio/<symbol>", methods=["DELETE"])
def portfolio_del(symbol: str):
    delete_holding(symbol, request.args.get("source") or None)
    return jsonify(portfolio_payload())


@app.route("/api/portfolio/clear", methods=["POST"])
def portfolio_clear():
    b = request.get_json(silent=True) or {}
    clear_portfolio(b.get("source") or None)
    return jsonify(portfolio_payload())


@app.route("/api/portfolio/import/preview", methods=["POST"])
def portfolio_import_preview():
    f = request.files.get("file")
    if not f or not f.filename:
        return jsonify({"error": "bad_input", "message": "Choose a holdings file (.xlsx or .csv)."}), 400
    try:
        parsed = brokers.parse_holdings_file(f.filename, f.read())
    except ValueError as e:
        return jsonify({"error": "bad_file", "message": str(e)}), 400
    return jsonify(parsed)


@app.route("/api/portfolio/import/confirm", methods=["POST"])
def portfolio_import_confirm():
    b = request.get_json(silent=True) or {}
    source = str(b.get("source") or "file").lower()
    if source not in ("zerodha", "groww", "kite", "file"):
        source = "file"
    rows = [r for r in (b.get("rows") or []) if isinstance(r, dict)]
    clean = []
    for r in rows:
        try:
            sym = str(r.get("symbol") or "").strip().upper()
            sh = float(r.get("shares") or 0)
            avg = float(r["avg_cost"]) if r.get("avg_cost") not in (None, "") else None
        except (TypeError, ValueError):
            continue
        if sym and sh > 0 and (avg is None or avg > 0):
            clean.append({"symbol": sym, "shares": sh, "avg_cost": avg, "isin": r.get("isin")})
    res = import_holdings(clean, source, "merge" if b.get("mode") == "merge" else "replace")
    return jsonify({**res, "portfolio": portfolio_payload()})


@app.route("/api/broker/status")
def broker_status():
    return jsonify(brokers.status())


@app.route("/api/broker/kite/login")
def kite_login():
    try:
        return redirect(brokers.kite_login_url())
    except ValueError as e:
        return redirect(f"/#portfolio?broker_error={requests_quote(str(e))}")


def requests_quote(s: str) -> str:
    from urllib.parse import quote
    return quote(s[:200])


@app.route("/api/broker/kite/callback")
def kite_callback():
    if request.args.get("status") != "success":
        return redirect("/#portfolio?broker_error=" + requests_quote("Zerodha login was cancelled."))
    try:
        brokers.kite_exchange(request.args.get("request_token", ""))
        rows = brokers.kite_holdings()
        res = import_holdings(rows, "zerodha", "replace")
        return redirect(f"/#portfolio?imported=zerodha&n={res['saved']}")
    except (ValueError, PermissionError) as e:
        return redirect("/#portfolio?broker_error=" + requests_quote(str(e)))
    except Exception as e:  # noqa: BLE001 - network etc.
        logger.warning("kite callback failed: %s", type(e).__name__)
        return redirect("/#portfolio?broker_error=" + requests_quote("Could not reach Zerodha."))


@app.route("/api/broker/<broker>/sync", methods=["POST"])
def broker_sync(broker: str):
    b = request.get_json(silent=True) or {}
    try:
        if broker == "kite":
            rows, source = brokers.kite_holdings(), "zerodha"
        elif broker == "groww":
            rows, source = brokers.groww_holdings(b.get("token")), "groww"
        else:
            return jsonify({"error": "unknown_broker"}), 404
    except PermissionError as e:
        return jsonify({"error": "auth", "message": str(e)}), 401
    except ValueError as e:
        return jsonify({"error": "broker", "message": str(e)}), 400
    except Exception as e:  # noqa: BLE001
        logger.warning("%s sync failed: %s", broker, type(e).__name__)
        return jsonify({"error": "network", "message": f"Could not reach {broker.title()}."}), 502
    res = import_holdings(rows, source, "replace")
    return jsonify({**res, "unmatched": [r["input"] for r in rows if not r.get("symbol")], "portfolio": portfolio_payload()})


@app.route("/api/broker/<broker>/disconnect", methods=["POST"])
def broker_disconnect(broker: str):
    if broker in ("kite", "groww"):
        brokers.disconnect(broker)
    return jsonify(brokers.status())


@app.route("/api/audit")
def audit():
    sym = request.args.get("symbol", "").strip().upper()
    limit = min(int(request.args.get("limit", 100)), 500)
    q = "SELECT * FROM security_audits"
    args: list = []
    if sym:
        q += " WHERE symbol=?"
        args.append(sym)
    q += " ORDER BY id DESC LIMIT ?"
    args.append(limit)
    with get_db() as conn:
        rows = [dict(r) for r in conn.execute(q, args)]
        summary = [dict(r) for r in conn.execute(
            "SELECT verdict, COUNT(*) n FROM security_audits GROUP BY verdict")]
    return jsonify({"rows": rows, "summary": summary})


@app.route("/api/status")
def status():
    return jsonify({
        "brand": "ALPHA SENTINEL", "session": md.market_session(), "uptime_s": round(time.time() - STARTED),
        "yfinance": md.YF_VERSION, "llm": llm_status(), "cache": get_cache_status(), **md.cache_stats(),
    })


def warm_up() -> None:
    time.sleep(1)
    try:
        fetch_market_indices()
        fetch_complete_stock_data("RELIANCE")
    except Exception as e:  # warm-up is best effort
        logger.info("warm-up skipped: %s", e)


if __name__ == "__main__":
    # Reload automatically when a project file changes, so updates take effect
    # without closing the Terminal window (set ALPHA_RELOAD=0 to turn this off).
    reload_on = os.getenv("ALPHA_RELOAD", "1") != "0"
    serving = not reload_on or os.environ.get("WERKZEUG_RUN_MAIN") == "true"
    if serving:
        start_cache_refresh()
        threading.Thread(target=warm_up, daemon=True).start()
    print(f"\n  ALPHA SENTINEL  ->  http://127.0.0.1:{PORT}\n  yfinance {md.YF_VERSION}  |  "
          f"Gemini narrative: {'on' if llm_status()['configured'] else 'off (rules only)'}\n")
    app.run(host="127.0.0.1", port=PORT, debug=False, threaded=True, use_reloader=reload_on,
            exclude_patterns=["*/_legacy_reference/*", "*/tests/*", "*.db", "*.db-*"] if reload_on else None)
