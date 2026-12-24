"""Alpha Sentinel - bring holdings in from Zerodha or Groww.

Three ways in, all local:

1. File upload (no account setup):
   * Zerodha Console  -> Portfolio -> Holdings -> Download (.xlsx or .csv)
   * Zerodha Kite web -> Holdings -> Download (.csv)
   * Groww            -> Stocks -> Holdings -> Download holdings statement (.xlsx)
   * any CSV / XLSX with a symbol (or ISIN / company name), quantity and average price column

2. Zerodha Kite Connect "Personal" API (free). Put KITE_API_KEY and
   KITE_API_SECRET in .env and set the app's redirect URL in the Kite developer
   console to  http://127.0.0.1:<port>/api/broker/kite/callback .
   Login happens on kite.zerodha.com; we only ever see the request token.

3. Groww Trade API. Paste the daily access token from
   groww.in -> Profile -> Settings -> Trading APIs (needs a Groww API plan).

Tokens are kept in the local SQLite file only and are never logged or sent
anywhere except the broker's own API host.
"""
from __future__ import annotations

import csv
import hashlib
import io
import logging
import os
import re
import sqlite3

import dbutil
import threading
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

import requests

import market_data as md
from nse_universe import NSE_UNIVERSE

logger = logging.getLogger("alpha_sentinel.brokers")

KITE_LOGIN = "https://kite.zerodha.com/connect/login"
KITE_API = "https://api.kite.trade"
GROWW_API = "https://api.groww.in"

_lock = threading.Lock()


def _db() -> sqlite3.Connection:
    from cache import CACHE_DB
    c = dbutil.connect(str(CACHE_DB), check_same_thread=False)
    c.row_factory = sqlite3.Row
    c.execute("""CREATE TABLE IF NOT EXISTS broker_tokens (
        broker TEXT PRIMARY KEY, token TEXT, user_name TEXT, created_at TEXT, expires_at TEXT, last_sync TEXT)""")
    return c


# ---------------------------------------------------------------------------
# ISIN -> NSE symbol
# ---------------------------------------------------------------------------
NSE_EQUITY_LIST = "https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv"


def isin_master() -> Dict[str, Dict[str, str]]:
    """ISIN -> {symbol, name} from NSE's listed-equities file (cached 7 days)."""
    def _f():
        try:
            r = requests.get(NSE_EQUITY_LIST, timeout=12, headers={
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/131.0 Safari/537.36"})
            if r.status_code != 200 or "ISIN" not in r.text[:400]:
                return {}
            out = {}
            for row in csv.DictReader(io.StringIO(r.text)):
                row = {k.strip().upper(): (v or "").strip() for k, v in row.items() if k}
                isin, sym = row.get("ISIN NUMBER"), row.get("SYMBOL")
                if isin and sym:
                    out[isin] = {"symbol": sym, "name": row.get("NAME OF COMPANY", "")}
            return out
        except requests.RequestException as e:
            logger.debug("EQUITY_L fetch failed: %s", e)
            return {}
    return md.cached("isin_master", "isin_master", _f, persist=True) or {}


def _clean_symbol(s: str) -> str:
    s = (s or "").strip().upper()
    s = re.sub(r"^(NSE|BSE)[:_ ]", "", s)
    s = re.sub(r"-(EQ|BE|BZ|SM|ST|GB|E1)$", "", s)
    s = s.replace("#", "").replace("*", "").strip()
    return s if re.fullmatch(r"[A-Z0-9&\-]{1,20}", s) else ""


_ISIN_RE = re.compile(r"IN[A-Z0-9]{10}")


def _name_key(n: str) -> str:
    n = re.sub(r"[^a-z0-9 ]", " ", (n or "").lower().replace("&", " and "))
    n = re.sub(r"\b(ltd|limited|inc|corp|corporation|co|company|the|india|pvt|private)\b", " ", n)
    return re.sub(r"\s+", " ", n).strip()


def resolve(symbol: str = "", isin: str = "", name: str = "") -> Tuple[Optional[str], str]:
    """Best NSE symbol for a holding row, and how it was matched.
    Broker trading symbols win; ISIN is used when there is no symbol (Groww
    statements), then the company name."""
    isin = (isin or "").strip().upper()
    sym = _clean_symbol(symbol)
    if sym and not _ISIN_RE.fullmatch(sym):
        return md.display_symbol(sym), "symbol"
    if isin and _ISIN_RE.fullmatch(isin):
        hit = isin_master().get(isin)
        if hit:
            return hit["symbol"], "ISIN (NSE list)"
        try:
            res = [r for r in md.search(isin) if not _ISIN_RE.fullmatch(r["symbol"])]
            if res:
                return md.display_symbol(res[0]["symbol"]), "ISIN (Yahoo search)"
        except Exception:  # noqa: BLE001
            pass
    if name:
        qn = _name_key(name)
        keys = [(s["symbol"], _name_key(s["name"])) for s in NSE_UNIVERSE]
        for sym_, n in keys:
            if n and n == qn:
                return sym_, "company name"
        for sym_, n in keys:
            if n and qn and (qn.startswith(n + " ") or n.startswith(qn + " ")):
                return sym_, "company name"
        try:
            res = [r for r in md.search(qn or name) if not _ISIN_RE.fullmatch(r["symbol"])]
            if res:
                return md.display_symbol(res[0]["symbol"]), "company name (Yahoo)"
        except Exception:  # noqa: BLE001
            pass
    return None, "unmatched"


# ---------------------------------------------------------------------------
# File import
# ---------------------------------------------------------------------------
COLS = {
    "symbol": ["symbol", "instrument", "trading symbol", "tradingsymbol", "scrip", "scrip name", "stock symbol", "ticker"],
    "name": ["stock name", "company name", "company", "security name", "name", "scheme name"],
    "isin": ["isin", "isin code", "isin no"],
    "qty": ["quantity", "qty.", "qty", "shares", "net quantity", "total quantity", "quantity available", "net qty"],
    "avg": ["average price", "avg. cost", "avg cost", "average buy price", "avg price", "average cost",
            "buy avg", "buy average", "average_price", "avg. price", "cost price"],
    "ltp": ["ltp", "previous closing price", "closing price", "last price", "current price", "market price"],
}
EXTRA_QTY = ["quantity discrepant", "quantity pledged (margin)", "quantity pledged (loan)"]  # Zerodha Console


def _norm(h: Any) -> str:
    return re.sub(r"\s+", " ", str(h or "").strip().lower())


def _rows_from_file(filename: str, data: bytes) -> List[List[Any]]:
    fn = filename.lower()
    if fn.endswith((".xlsx", ".xlsm")):
        try:
            import openpyxl  # noqa: WPS433
        except ImportError as e:
            raise ValueError("Reading .xlsx needs the openpyxl package (pip install openpyxl)") from e
        wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        rows: List[List[Any]] = []
        for ws in wb.worksheets:
            sheet = [list(r) for r in ws.iter_rows(values_only=True)]
            if _find_header(sheet)[0] is not None:
                return sheet
            rows = rows or sheet
        return rows
    if fn.endswith(".xls"):
        raise ValueError("Old .xls files are not supported. Open it and save as .xlsx or .csv, then upload again.")
    text = data.decode("utf-8-sig", errors="replace")
    dialect = csv.Sniffer().sniff(text[:2048], delimiters=",;\t") if text.strip() else csv.excel
    return [r for r in csv.reader(io.StringIO(text), dialect)]


def _find_header(rows: List[List[Any]]) -> Tuple[Optional[int], Dict[str, int]]:
    for i, row in enumerate(rows[:40]):
        names = [_norm(c) for c in row]
        m: Dict[str, int] = {}
        for key, opts in COLS.items():
            for j, h in enumerate(names):
                if h in opts and key not in m:
                    m[key] = j
        if ("symbol" in m or "isin" in m or "name" in m) and "qty" in m:
            # Zerodha Console: total = available + discrepant + pledged
            extra = [j for j, h in enumerate(names) if h in EXTRA_QTY]
            if extra:
                m["_extra_qty"] = extra  # type: ignore[assignment]
            return i, m
    return None, {}


def _num(v: Any) -> Optional[float]:
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).replace(",", "").replace("₹", "").replace("Rs.", "").strip()
    try:
        return float(s)
    except ValueError:
        return None


def detect_broker(filename: str, rows: List[List[Any]], header: Dict[str, int]) -> str:
    flat = " ".join(_norm(c) for r in rows[:15] for c in r if c)
    if "groww" in flat or "average buy price" in flat:
        return "groww"
    if "zerodha" in flat or "quantity available" in flat or "avg. cost" in flat or "client id" in flat:
        return "zerodha"
    return "file"


def parse_holdings_file(filename: str, data: bytes) -> Dict[str, Any]:
    if len(data) > 5 * 1024 * 1024:
        raise ValueError("File is larger than 5 MB - that does not look like a holdings statement.")
    rows = _rows_from_file(filename, data)
    hi, cols = _find_header(rows)
    if hi is None:
        raise ValueError("Could not find a holdings table. The file needs columns for the stock (symbol, ISIN or "
                         "name), quantity and average price.")
    broker = detect_broker(filename, rows, cols)
    out, skipped = [], []
    for r in rows[hi + 1:]:
        if not r or all(c in (None, "") for c in r):
            continue
        cell = lambda k: r[cols[k]] if k in cols and cols[k] < len(r) else None  # noqa: E731
        qty = _num(cell("qty"))
        for j in cols.get("_extra_qty", []):  # type: ignore[union-attr]
            if j < len(r):
                qty = (qty or 0) + (_num(r[j]) or 0)
        raw_sym, isin, name = str(cell("symbol") or ""), str(cell("isin") or ""), str(cell("name") or "")
        label = raw_sym or name or isin
        if _norm(label) in ("total", "grand total", "") or qty is None:
            continue
        avg = _num(cell("avg"))
        if not qty or qty <= 0:
            skipped.append({"row": label, "reason": "zero quantity"})
            continue
        sym, how = resolve(raw_sym, isin, name)
        out.append({"input": label.strip(), "isin": isin.strip() or None, "symbol": sym, "match": how,
                    "shares": qty, "avg_cost": avg, "file_ltp": _num(cell("ltp"))})
    if not out:
        raise ValueError("The holdings table was found but it has no rows with a positive quantity.")
    return {"broker": broker, "rows": out, "skipped": skipped,
            "unmatched": [r["input"] for r in out if not r["symbol"]],
            "missing_cost": [r["symbol"] or r["input"] for r in out if not r["avg_cost"]]}


# ---------------------------------------------------------------------------
# Token storage
# ---------------------------------------------------------------------------
def _save_token(broker: str, token: str, user: str = "", expires: Optional[datetime] = None) -> None:
    with _lock, _db() as c:
        c.execute("""INSERT INTO broker_tokens VALUES (?, ?, ?, ?, ?, NULL)
                     ON CONFLICT(broker) DO UPDATE SET token=excluded.token, user_name=excluded.user_name,
                     created_at=excluded.created_at, expires_at=excluded.expires_at""",
                  (broker, token, user, md.now_ist().isoformat(), expires.isoformat() if expires else None))


def _get_token(broker: str) -> Optional[Dict[str, Any]]:
    with _db() as c:
        r = c.execute("SELECT * FROM broker_tokens WHERE broker=?", (broker,)).fetchone()
    if not r or not r["token"]:
        return None
    d = dict(r)
    if d.get("expires_at"):
        try:
            if datetime.fromisoformat(d["expires_at"]) <= md.now_ist():
                return None
        except ValueError:
            pass
    return d


def _mark_sync(broker: str) -> None:
    with _lock, _db() as c:
        c.execute("UPDATE broker_tokens SET last_sync=? WHERE broker=?", (md.now_ist().isoformat(), broker))


def disconnect(broker: str) -> None:
    with _lock, _db() as c:
        c.execute("DELETE FROM broker_tokens WHERE broker=?", (broker,))


def _next_6am() -> datetime:
    now = md.now_ist()
    t = now.replace(hour=6, minute=0, second=0, microsecond=0)
    return t if now < t else t + timedelta(days=1)


def status() -> Dict[str, Any]:
    kite_cfg = bool(os.getenv("KITE_API_KEY") and os.getenv("KITE_API_SECRET"))
    out = {}
    for b in ("kite", "groww"):
        t = _get_token(b)
        with _db() as c:
            r = c.execute("SELECT last_sync, user_name FROM broker_tokens WHERE broker=?", (b,)).fetchone()
        out[b] = {"connected": bool(t), "last_sync": r["last_sync"] if r else None,
                  "user": (r["user_name"] if r else None) or None}
    out["kite"]["configured"] = kite_cfg
    out["groww"]["configured"] = True
    return out


# ---------------------------------------------------------------------------
# Zerodha Kite Connect
# ---------------------------------------------------------------------------
def kite_login_url() -> str:
    key = os.getenv("KITE_API_KEY")
    if not key:
        raise ValueError("Add KITE_API_KEY and KITE_API_SECRET to .env (free 'Personal' app on developers.kite.trade).")
    return f"{KITE_LOGIN}?v=3&api_key={requests.utils.quote(key)}"


def kite_exchange(request_token: str) -> Dict[str, Any]:
    key, secret = os.getenv("KITE_API_KEY"), os.getenv("KITE_API_SECRET")
    if not key or not secret:
        raise ValueError("KITE_API_KEY / KITE_API_SECRET missing in .env")
    if not re.fullmatch(r"[A-Za-z0-9]{8,64}", request_token or ""):
        raise ValueError("Invalid request token from Kite")
    checksum = hashlib.sha256(f"{key}{request_token}{secret}".encode()).hexdigest()
    r = requests.post(f"{KITE_API}/session/token", data={"api_key": key, "request_token": request_token,
                                                          "checksum": checksum},
                      headers={"X-Kite-Version": "3"}, timeout=12)
    j = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    if r.status_code != 200 or j.get("status") != "success":
        raise ValueError(f"Kite login failed: {j.get('message') or r.status_code}")
    d = j["data"]
    _save_token("kite", d["access_token"], d.get("user_name") or d.get("user_id") or "", _next_6am())
    return {"user": d.get("user_name") or d.get("user_id")}


def kite_holdings() -> List[Dict[str, Any]]:
    t = _get_token("kite")
    key = os.getenv("KITE_API_KEY")
    if not t or not key:
        raise PermissionError("Zerodha session expired (Kite tokens end at 6 AM). Connect again.")
    r = requests.get(f"{KITE_API}/portfolio/holdings", timeout=12,
                     headers={"X-Kite-Version": "3", "Authorization": f"token {key}:{t['token']}"})
    if r.status_code in (401, 403):
        disconnect("kite")
        raise PermissionError("Zerodha rejected the session. Connect again.")
    j = r.json()
    if j.get("status") != "success":
        raise ValueError(j.get("message") or "Kite holdings call failed")
    rows = []
    for h in j.get("data") or []:
        qty = (h.get("quantity") or 0) + (h.get("t1_quantity") or 0) + (h.get("collateral_quantity") or 0)
        if qty <= 0:
            continue
        sym, how = resolve(h.get("tradingsymbol", ""), h.get("isin", ""))
        rows.append({"input": h.get("tradingsymbol"), "isin": h.get("isin"), "symbol": sym, "match": how,
                     "shares": qty, "avg_cost": h.get("average_price"), "file_ltp": h.get("last_price")})
    _mark_sync("kite")
    return rows


# ---------------------------------------------------------------------------
# Groww Trade API
# ---------------------------------------------------------------------------
def groww_holdings(token: Optional[str] = None) -> List[Dict[str, Any]]:
    if token:
        token = token.strip()
        if not re.fullmatch(r"[A-Za-z0-9._\-]{20,4096}", token):
            raise ValueError("That does not look like a Groww access token.")
        _save_token("groww", token, "", _next_6am())
    t = _get_token("groww")
    if not t:
        raise PermissionError("Paste today's Groww access token (Groww tokens expire at 6 AM).")
    r = requests.get(f"{GROWW_API}/v1/holdings/user", timeout=12, headers={
        "Authorization": f"Bearer {t['token']}", "Accept": "application/json", "X-API-VERSION": "1.0"})
    if r.status_code in (401, 403):
        disconnect("groww")
        raise PermissionError("Groww rejected the token. Generate a fresh one and paste it again.")
    j = r.json()
    if j.get("status") != "SUCCESS":
        raise ValueError((j.get("error") or {}).get("message") if isinstance(j.get("error"), dict) else "Groww holdings call failed")
    rows = []
    for h in (j.get("payload") or {}).get("holdings") or []:
        qty = h.get("quantity") or 0
        if qty <= 0:
            continue
        sym, how = resolve(h.get("trading_symbol", ""), h.get("isin", ""))
        rows.append({"input": h.get("trading_symbol"), "isin": h.get("isin"), "symbol": sym, "match": how,
                     "shares": qty, "avg_cost": h.get("average_price"), "file_ltp": None})
    _mark_sync("groww")
    return rows
