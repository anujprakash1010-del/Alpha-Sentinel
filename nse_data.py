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
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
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


# ---------------------------------------------------------------------------
# Shareholding-pattern XBRL (the detailed SEBI format filed every quarter)
# ---------------------------------------------------------------------------
_PCT_RE = re.compile(r'<in-bse-shp:ShareholdingAsAPercentageOfTotalNumberOfShares contextRef="([^"]+)"[^>]*>([^<]*)<')
_NAME_RE = re.compile(r'<in-bse-shp:NameOfTheShareholder contextRef="([^"]+)"[^>]*>([^<]*)<')
_HOLDERS_RE = re.compile(r'<in-bse-shp:NumberOfShareholders contextRef="ShareholdingPattern(?:_Context)?I"[^>]*>([^<]*)<')
# promoter-side categories (individual names are listed under these)
_PROMOTER_CATS = ("individualsorhuf", "individualsorhinduundividedfamily", "othersindianshareholders",
                  "otherindianshareholders", "individualsforeign", "othersforeignshareholders",
                  "otherforeignshareholders", "nonresidentindividualsorforeignindividuals")

# key, label, category contexts summed (normalised: lower-case, no "_ContextI" / trailing "I")
SHP_CATEGORIES = [
    ("promoter", "Promoter & group", ["shareholdingofpromoterandpromotergroup"]),
    ("fii", "Foreign institutions (FII/FPI)", ["institutionsforeign"]),
    ("mf", "Mutual funds", ["mutualfundsoruti"]),
    ("insurance", "Insurance companies", ["insurancecompanies"]),
    ("other_dii", "Other domestic institutions", []),  # derived: DII total - MF - insurance
    ("retail", "Retail (≤ ₹2 lakh)", ["residentindividualshareholdersholdingnominalsharecapitaluptorstwolakh"]),
    ("hni", "HNI individuals (> ₹2 lakh)", ["residentindividualshareholdersholdingnominalsharecapitalinexcessofrstwolakh"]),
    ("others", "Corporates, NRIs, govt & others", []),  # derived remainder
]


def _norm_ctx(ctx: str) -> str:
    """'MutualFundsOrUTI_ContextI' (2025+) and 'MutualFundsOrUtiI' (2022 taxonomy) -> 'mutualfundsoruti'."""
    c = ctx[:-len("_ContextI")] if ctx.endswith("_ContextI") else (ctx[:-1] if ctx.endswith("I") else ctx)
    return c.lower()


def parse_shp_xbrl(xml: str) -> Dict[str, Any]:
    raw: Dict[str, float] = {}
    named: Dict[str, float] = {}
    for ctx, val in _PCT_RE.findall(xml):
        f = safe_float(val)
        if f is None:
            continue
        if ctx.endswith("_ContextI") or (ctx.endswith("I") and not re.search(r"\d+I$", ctx)):
            raw[_norm_ctx(ctx)] = f
        else:
            named[ctx] = f
    if "shareholdingofpromoterandpromotergroup" not in raw and "publicshareholding" not in raw:
        return {}
    # some filings state percentages as fractions (0.5044), others as percent (50.44)
    total = raw.get("shareholdingpattern")
    if total is None:
        total = raw.get("shareholdingofpromoterandpromotergroup", 0) + raw.get("publicshareholding", 0)
    k = 100.0 if total <= 1.5 else 1.0
    get = lambda c: raw.get(c, 0.0) * k  # noqa: E731
    out: Dict[str, float] = {}
    for key, _label, ctxs in SHP_CATEGORIES:
        if ctxs:
            out[key] = sum(get(c) for c in ctxs)
    dii = get("institutionsdomestic")
    out["dii"] = dii
    out["other_dii"] = max(0.0, dii - out["mf"] - out["insurance"])
    known = out["promoter"] + out["fii"] + dii + out["retail"] + out["hni"]
    out["others"] = max(0.0, 100.0 - known)
    out = {kk: round(v, 2) for kk, v in out.items()}

    holders = []
    for ctx, name in _NAME_RE.findall(xml):
        if ctx.startswith("D_"):                       # 2025+: D_<Cat>_ContextNN -> <Cat>_ContextNN
            base = ctx[2:]
            cat = base.split("_Context")[0].lower()
        elif ctx.endswith("D"):                        # 2022: DetailsOfSharesHeldBy<Cat>NNND -> ...NNNI
            base = ctx[:-1] + "I"
            cat = re.sub(r"^detailsofsharesheldby|\d+$", "", ctx[:-1].lower())
        else:
            continue
        p = named.get(base)
        if p is None:
            continue
        p *= k
        if p < 1.0:
            continue
        group = "promoter" if cat.startswith(_PROMOTER_CATS) else "public"
        holders.append({"name": name.strip(), "pct": round(p, 2), "group": group})
    seen, top = set(), []
    for h in sorted(holders, key=lambda h: -h["pct"]):
        if h["name"].lower() in seen:
            continue
        seen.add(h["name"].lower())
        top.append(h)
    n = _HOLDERS_RE.search(xml)
    return {"breakdown": out, "top_holders": top[:12],
            "shareholders": int(float(n.group(1))) if n and safe_float(n.group(1)) is not None else None}


def _fetch_xbrl(url: str) -> Dict[str, Any]:
    if not url or not url.startswith("https://nsearchives.nseindia.in/"):
        return {}  # validate the document source

    def _f():
        try:
            r = _get_session().get(url, timeout=10)
            if r.status_code != 200 or "<xbrli:xbrl" not in r.text[:3000]:
                return {}
            return parse_shp_xbrl(r.text)
        except requests.RequestException as e:
            logger.debug("XBRL %s failed: %s", url, e)
            return {}
    return cached(f"shp_xbrl2:{url}", "filing", _f, persist=True) or {}


_Q_ENDS = {(3, 31), (6, 30), (9, 30), (12, 31)}


def _quarter_rows(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Keep one filing per quarter-end (NSE also lists ad-hoc filings for
    bonus issues, mergers etc., which would distort QoQ / YoY changes)."""
    out, seen = [], set()
    for r in rows:
        try:
            d = datetime.strptime(str(r.get("date")).title(), "%d-%b-%Y")
        except ValueError:
            continue
        if (d.month, d.day) not in _Q_ENDS:
            continue
        q = f"{d.year}-{d.month:02d}"
        if q in seen:
            continue
        seen.add(q)
        r = dict(r)
        r["quarter"] = d.strftime("%b %y")
        r["iso"] = d.strftime("%Y-%m-%d")
        out.append(r)
    return out


def get_governance(symbol: str) -> Dict[str, Any]:
    """Promoter holding trend and pledge % for an NSE symbol."""
    sym = symbol.upper()

    def _f():
        out: Dict[str, Any] = {"source": "NSE India public filings", "available": False}
        shp = _get_json("/api/corporate-share-holdings-master", {"index": "equities", "symbol": sym})
        rows: List[Dict[str, Any]] = []
        if isinstance(shp, list):
            for rec in shp[:20]:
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
        rows = _quarter_rows(rows)[:8]
        if rows:
            # detailed category split from each quarter's XBRL filing (in parallel, cached for good)
            with ThreadPoolExecutor(max_workers=4) as ex:
                parsed = list(ex.map(lambda r: _fetch_xbrl(r.get("xbrl")), rows))
            for r, p in zip(rows, parsed):
                if p.get("breakdown"):
                    r["breakdown"] = p["breakdown"]
                    r["shareholders"] = p.get("shareholders")
            if parsed and parsed[0].get("top_holders"):
                out["top_holders"] = parsed[0]["top_holders"]
            out["categories"] = [{"key": k, "label": lab} for k, lab, _ in SHP_CATEGORIES]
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

    data = cached(f"nse_gov3:{sym}", "holders", _f, persist=True) or {}
    data = dict(data)
    data.setdefault("available", False)
    data["links"] = filing_links(sym)
    return data


_NUM_RE = re.compile(r"^[A-Z0-9&\-]+$")


def valid_nse_symbol(symbol: str) -> bool:
    return bool(_NUM_RE.match(symbol.upper()))
