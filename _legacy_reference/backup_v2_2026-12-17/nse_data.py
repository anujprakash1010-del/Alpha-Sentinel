"""Alpha Sentinel - NSE India public data (best effort).

Yahoo Finance has no promoter-holding or pledge data for Indian companies,
so this module reads NSE's own public JSON endpoints, the same ones the
nseindia.com filing pages use:

  /api/corporate-share-holdings-master   quarterly promoter / public split
  /api/corporate-pledgedata              promoter pledge disclosures

NSE requires browser-like headers and a cookie from its home page. It also
rate-limits and blocks some networks. Everything here therefore fails soft:
on any error the caller gets {"available": False, ...} plus direct links to
the official filing pages, and the scoring engine treats the value as
unknown instead of assuming it is clean.
"""
from __future__ import annotations

import logging
import re
import threading
import time
from typing import Any, Dict, List, Optional

import requests

from market_data import cached, safe_float

logger = logging.getLogger("alpha_sentinel.nse")

BASE = "https://www.nseindia.com"
HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": f"{BASE}/companies-listing/corporate-filings-shareholding-pattern",
}

_session: Optional[requests.Session] = None
_session_ts = 0.0
_lock = threading.Lock()
_blocked_until = 0.0  # back off for a while after NSE refuses us


def _get_session() -> requests.Session:
    global _session, _session_ts
    with _lock:
        if _session is None or time.time() - _session_ts > 600:
            s = requests.Session()
            s.headers.update(HEADERS)
            try:
                s.get(BASE, timeout=6)
            except requests.RequestException as e:
                logger.debug("NSE warm-up failed: %s", e)
            _session, _session_ts = s, time.time()
        return _session


def _get_json(path: str, params: Dict[str, str]) -> Any:
    global _blocked_until
    if time.time() < _blocked_until:
        return None
    try:
        r = _get_session().get(f"{BASE}{path}", params=params, timeout=8)
        if r.status_code in (401, 403):
            # cookie expired: refresh once
            global _session
            _session = None
            r = _get_session().get(f"{BASE}{path}", params=params, timeout=8)
        if r.status_code != 200:
            if r.status_code in (401, 403, 429):
                _blocked_until = time.time() + 300
            return None
        return r.json()
    except (requests.RequestException, ValueError) as e:
        logger.debug("NSE %s failed: %s", path, e)
        _blocked_until = time.time() + 120
        return None


def filing_links(symbol: str) -> Dict[str, str]:
    s = symbol.upper()
    return {
        "shareholding": f"{BASE}/companies-listing/corporate-filings-shareholding-pattern?symbol={s}&tabIndex=equity",
        "pledge": f"{BASE}/companies-listing/corporate-filings-pledged-data?symbol={s}",
        "brsr": f"{BASE}/companies-listing/corporate-filings-bussiness-sustainabilitiy-reports",
        "annual_reports": f"{BASE}/companies-listing/corporate-filings-annual-reports?symbol={s}",
        "results": f"{BASE}/companies-listing/corporate-filings-financial-results?symbol={s}",
        "quote": f"{BASE}/get-quotes/equity?symbol={s}",
    }


def _find_pledge_pct(record: Any) -> Optional[float]:
    """Pick the 'pledged as % of promoter holding' field out of an NSE record."""
    if not isinstance(record, dict):
        return None
    best = None
    for k, v in record.items():
        kl = k.lower()
        if "pledg" in kl or "encumb" in kl:
            if any(t in kl for t in ("per", "pct", "%")):
                f = safe_float(str(v).replace("%", "").replace(",", "")) if v is not None else None
                if f is not None and 0 <= f <= 100:
                    # prefer the share-of-promoter-holding figure when both exist
                    if best is None or "promot" in kl:
                        best = f
    return best


def get_governance(symbol: str) -> Dict[str, Any]:
    """Promoter holding trend and pledge % for an NSE symbol."""
    sym = symbol.upper()

    def _f():
        out: Dict[str, Any] = {"source": "NSE India public filings", "available": False}
        shp = _get_json("/api/corporate-share-holdings-master", {"index": "equities", "symbol": sym})
        rows: List[Dict[str, Any]] = []
        if isinstance(shp, list):
            for rec in shp[:12]:
                prom = safe_float(rec.get("pr_and_prgrp"))
                pub = safe_float(rec.get("public_val"))
                if prom is None and pub is None:
                    continue
                rows.append({
                    "date": rec.get("date"),
                    "promoter_pct": prom,
                    "public_pct": pub,
                    "employee_trusts_pct": safe_float(rec.get("employeeTrusts")),
                    "xbrl": rec.get("xbrl"),
                })
        if rows:
            out["available"] = True
            out["shareholding"] = rows
            out["promoter_pct"] = rows[0]["promoter_pct"]
            if len(rows) > 1 and rows[0]["promoter_pct"] is not None and rows[1]["promoter_pct"] is not None:
                out["promoter_change_qoq"] = round(rows[0]["promoter_pct"] - rows[1]["promoter_pct"], 2)
            if len(rows) > 4 and rows[0]["promoter_pct"] is not None and rows[4]["promoter_pct"] is not None:
                out["promoter_change_yoy"] = round(rows[0]["promoter_pct"] - rows[4]["promoter_pct"], 2)

        pled = _get_json("/api/corporate-pledgedata", {"index": "equities", "symbol": sym})
        records = None
        if isinstance(pled, dict):
            records = pled.get("data") or pled.get("rows")
        elif isinstance(pled, list):
            records = pled
        if isinstance(records, list) and records:
            pct = _find_pledge_pct(records[0])
            if pct is not None:
                out["pledge_pct"] = pct
                out["pledge_as_of"] = records[0].get("shp") or records[0].get("date") or records[0].get("asOnDate")
                out["available"] = True
        elif isinstance(records, list) and not records and pled is not None:
            # NSE answered with an empty list: no pledge disclosure on file
            out["pledge_pct"] = 0.0
            out["pledge_note"] = "No promoter pledge disclosure found on NSE (treated as 0%)"
            out["pledge_inferred"] = True
        # nothing usable -> empty, so the short retry TTL applies
        return out if (out["available"] or "pledge_pct" in out) else {}

    data = cached(f"nse_gov:{sym}", "holders", _f, persist=True) or {}
    data = dict(data)
    data.setdefault("available", False)
    data["links"] = filing_links(sym)
    return data


_NUM_RE = re.compile(r"^[A-Z0-9&\-]+$")


def valid_nse_symbol(symbol: str) -> bool:
    return bool(_NUM_RE.match(symbol.upper()))
