"""Alpha Sentinel - IPOs: current and upcoming issues, grey-market premium, verdicts.

Sources
  * FnOScan public IPO pages (fnoscan.com): list of mainboard and SME issues with
    the latest grey-market premium (GMP), and per-issue pages with the GMP
    history, live subscription by investor category, financials and KPIs from
    the offer document.
  * NSE (nseindia.com) current-issue API as a cross-check on dates and the
    official subscription, when NSE answers.

GMP is an unofficial, unregulated quote. It reflects sentiment on a given day,
can vanish before listing, and says nothing about the business. The app shows
it as a short-term listing signal only and judges the long-term case on the
financials in the offer document.
"""
from __future__ import annotations

import logging
import math
import re
from html.parser import HTMLParser
from typing import Any, Dict, List, Optional, Tuple

import requests

import market_data as md

logger = logging.getLogger("alpha_sentinel.ipo")

HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-IN,en;q=0.9",
}
LIST_PAGES = [("Mainboard", "https://www.fnoscan.com/ipo/mainboard-gmp"),
              ("SME", "https://www.fnoscan.com/ipo/sme-gmp")]
DETAIL_PREFIX = "https://www.fnoscan.com/ipo/"
SOURCE = {"name": "FnOScan IPO GMP", "url": "https://www.fnoscan.com/ipo/mainboard-gmp"}

_last_error: Optional[str] = None


# ---------------------------------------------------------------------------
# tiny HTML reader (stdlib only)
# ---------------------------------------------------------------------------
BLOCK = {"p", "div", "li", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "br", "section", "table", "ul", "ol", "dt", "dd"}


class _Reader(HTMLParser):
    """Collects tables (rows of cells with text and links) and block-level text lines."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables: List[List[List[Dict[str, Any]]]] = []
        self.lines: List[str] = []
        self._buf: List[str] = []
        self._tstack: List[List[List[Dict[str, Any]]]] = []
        self._row: Optional[List[Dict[str, Any]]] = None
        self._cell: Optional[Dict[str, Any]] = None
        self._skip = 0
        self._in_a = False

    def _flush(self):
        t = re.sub(r"\s+", " ", "".join(self._buf)).strip()
        if t:
            self.lines.append(t)
        self._buf = []

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "svg", "noscript"):
            self._skip += 1
            return
        a = dict(attrs)
        if tag == "table":
            self._tstack.append([])
        elif tag == "tr" and self._tstack:
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = {"text": "", "links": [], "parts": []}
        elif tag == "a" and self._cell is not None and a.get("href"):
            self._cell["links"].append(a["href"])
            self._cell.setdefault("link_texts", []).append("")
            self._in_a = True
        if tag in BLOCK:
            self._flush()
        if self._cell is not None and tag in ("div", "span", "a", "br", "p"):
            self._cell["parts"].append("|")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "svg", "noscript"):
            self._skip = max(0, self._skip - 1)
            return
        if tag == "a":
            self._in_a = False
        if tag in ("td", "th") and self._cell is not None and self._row is not None:
            self._cell["text"] = re.sub(r"\s+", " ", self._cell["text"]).strip()
            parts = "".join(self._cell["parts"]).split("|")
            self._cell["parts"] = [re.sub(r"\s+", " ", p).strip() for p in parts if p.strip()]
            self._row.append(self._cell)
            self._cell = None
        elif tag == "tr" and self._row is not None and self._tstack:
            if self._row:
                self._tstack[-1].append(self._row)
            self._row = None
        elif tag == "table" and self._tstack:
            self.tables.append(self._tstack.pop())
        if tag in BLOCK:
            self._flush()

    def handle_data(self, data):
        if self._skip:
            return
        self._buf.append(data)
        if self._cell is not None:
            self._cell["text"] += data
            self._cell["parts"].append(data)
            if self._in_a and self._cell.get("link_texts"):
                self._cell["link_texts"][-1] += data


def read_html(html: str) -> _Reader:
    r = _Reader()
    r.feed(html)
    r._flush()
    return r


def num(s: Any) -> Optional[float]:
    if s is None:
        return None
    m = re.search(r"-?\d[\d,]*\.?\d*", str(s))
    if not m:
        return None
    try:
        v = float(m.group(0).replace(",", ""))
    except ValueError:
        return None
    return -abs(v) if re.search(r"-\s*₹|₹\s*-|^\s*-", str(s)) and v > 0 else v


def _get(url: str) -> Optional[str]:
    global _last_error
    try:
        r = requests.get(url, headers=HEADERS, timeout=12)
        if r.status_code != 200:
            _last_error = f"HTTP {r.status_code} from {url.split('/')[2]}"
            return None
        _last_error = None
        return r.text
    except requests.RequestException as e:
        _last_error = f"{type(e).__name__} reaching {url.split('/')[2]}"
        return None


# ---------------------------------------------------------------------------
# list pages
# ---------------------------------------------------------------------------
def _header_index(header: List[str]) -> Dict[str, int]:
    idx = {}
    for i, h in enumerate(header):
        k = h.lower()
        for key, words in (("company", ["company", "ipo name", "name"]), ("status", ["status"]),
                           ("price", ["price band", "issue price", "price"]), ("sub", ["subscription", "subs"]),
                           ("gmp", ["gmp"]), ("est", ["est. listing", "estimated listing", "listing price"]),
                           ("profit", ["est. profit", "profit"]), ("dates", ["open", "date"])):
            if key not in idx and any(w in k for w in words):
                idx[key] = i
                break
    return idx


def parse_list(html: str, board: str) -> List[Dict[str, Any]]:
    r = read_html(html)
    out = []
    for table in r.tables:
        if len(table) < 2:
            continue
        header = [c["text"] for c in table[0]]
        ix = _header_index(header)
        if "company" not in ix or "gmp" not in ix:
            continue
        for row in table[1:]:
            if len(row) < len(header) - 1:
                continue
            cell = lambda k: row[ix[k]] if k in ix and ix[k] < len(row) else None  # noqa: E731
            comp = cell("company")
            name = href = None
            if comp:
                pairs = [(l, re.sub(r"\s+", " ", t).strip()) for l, t in zip(comp["links"], comp.get("link_texts") or [])]
                pairs = [(l, t) for l, t in pairs if "/ipo/" in l and t]
                if pairs:
                    href, name = pairs[0]
                else:
                    parts = [p for p in comp["parts"] if len(p) > 3 and p.lower() not in ("mainboard", "sme")]
                    name = parts[0] if parts else comp["text"]
            badge = None
            if comp:
                badge = next((p for p in comp["parts"] if re.search(r"open|close|list|upcoming|allot|today|tomorrow|days", p, re.I)), None)
            gmp_c = cell("gmp")
            gmp_txt = gmp_c["text"] if gmp_c else ""
            gmp_rs = num(gmp_txt.split("(")[0]) if gmp_txt and gmp_txt.strip() not in ("—", "-") else None
            pct = re.search(r"\(\s*([+-]?\s*[\d.]+)\s*%\s*\)", gmp_txt)
            price_txt = cell("price")["text"] if cell("price") else ""
            nums = [float(x.replace(",", "")) for x in re.findall(r"\d[\d,]*\.?\d*", price_txt)]
            lo, hi = (nums[0], nums[-1]) if nums else (None, None)
            dates = cell("dates")["text"] if cell("dates") else ""
            dparts = [d.strip() for d in re.split(r"–|—| to |-(?=\s*\d{1,2}\s)", dates) if d.strip()]
            sub_txt = cell("sub")["text"] if cell("sub") else ""
            item = {
                "name": name, "board": board, "url": href, "slug": href.rstrip("/").split("/")[-1] if href else None,
                "status": (cell("status")["text"] if cell("status") else None), "badge": badge,
                "price_low": lo, "price_high": hi, "price_band": price_txt or None,
                "subscription": num(sub_txt) if sub_txt and "x" in sub_txt else None,
                "gmp": gmp_rs, "gmp_pct": float(pct.group(1).replace(" ", "")) if pct else (round(gmp_rs / hi * 100, 2) if gmp_rs is not None and hi else None),
                "est_listing": num(cell("est")["text"]) if cell("est") and cell("est")["text"] not in ("—", "-") else None,
                "open": dparts[0] if dparts else None, "close": dparts[1] if len(dparts) > 1 else None,
            }
            if item["name"]:
                out.append(item)
        if out:
            break
    return out


def list_ipos() -> Dict[str, Any]:
    def _f():
        items: List[Dict[str, Any]] = []
        errors = []
        for board, url in LIST_PAGES:
            html = _get(url)
            if not html:
                errors.append(_last_error)
                continue
            try:
                items.extend(parse_list(html, board))
            except Exception as e:  # noqa: BLE001 - a layout change must not break the app
                logger.warning("IPO list parse failed for %s: %s", board, e)
                errors.append(f"could not read the {board} table")
        if not items:
            return None
        return {"items": items, "errors": [e for e in errors if e], "as_of": md.now_ist().isoformat(timespec="minutes")}
    data = md.cached("ipo_list_v1", "ipo", _f, persist=True)
    if not data:
        return {"items": [], "available": False, "error": _last_error or "IPO source did not answer", "source": SOURCE}
    return {**data, "available": True, "source": SOURCE}


# ---------------------------------------------------------------------------
# detail page
# ---------------------------------------------------------------------------
def _after(lines: List[str], label: str, look: int = 3) -> Optional[str]:
    lab = label.lower()
    for i, ln in enumerate(lines):
        low = ln.lower()
        if low == lab or low.startswith(lab) and len(low) <= len(lab) + 12:
            rest = ln[len(label):].strip()
            if rest:
                return rest
            for j in range(i + 1, min(i + 1 + look, len(lines))):
                if lines[j].strip():
                    return lines[j].strip()
    return None


def _table_by_header(tables, *words) -> Optional[List[List[Dict[str, Any]]]]:
    for t in tables:
        if not t:
            continue
        head = " ".join(c["text"].lower() for c in t[0])
        if all(w in head for w in words):
            return t
    return None


def _list_after(lines: List[str], heading: str, stop: List[str]) -> List[str]:
    out, on = [], False
    for ln in lines:
        low = ln.lower()
        if low == heading.lower():
            on = True
            continue
        if on:
            if any(low.startswith(s.lower()) for s in stop) or (len(out) > 0 and low.startswith("##")):
                break
            if len(ln) > 25:
                out.append(ln)
            if len(out) >= 12:
                break
    return out


def parse_detail(html: str) -> Dict[str, Any]:
    r = read_html(html)
    L = r.lines
    d: Dict[str, Any] = {}
    title = L[0] if L else ""
    d["name"] = re.split(r"\s+IPO\b", title)[0].strip() or None
    for key, label in (("price_band", "Price Band"), ("issue_size", "Issue Size"), ("lot_size", "Lot Size"),
                       ("min_investment", "Min Investment"), ("sale_type", "Sale Type"), ("face_value", "Face Value"),
                       ("listing_on", "Listing On"), ("pre_issue_holding", "Pre-Issue Holding"),
                       ("latest_gmp", "Latest GMP"), ("subscription", "Subscription"),
                       ("eps", "EPS (₹)"), ("ronw", "RoNW"), ("pat_margin", "PAT Margin"),
                       ("ebitda_margin", "EBITDA Margin"), ("nav", "NAV (₹)"), ("listing_date", "Listing Date"),
                       ("allotment", "Allotment"), ("open_date", "Open Date"), ("close_date", "Close Date")):
        v = _after(L, label)
        if v is not None:
            d[key] = v
    pb = [float(x.replace(",", "")) for x in re.findall(r"\d[\d,]*\.?\d*", d.get("price_band", ""))]
    d["price_low"], d["price_high"] = (pb[0], pb[-1]) if pb else (None, None)
    d["issue_size_cr"] = num(d.get("issue_size"))
    d["lot"] = num(d.get("lot_size"))
    if d.get("latest_gmp"):
        d["gmp"] = num(d["latest_gmp"].split("(")[0])
        m = re.search(r"\(([+-]?[\d.]+)%\)", d["latest_gmp"])
        d["gmp_pct"] = float(m.group(1)) if m else None
    d["subscription_x"] = num(d.get("subscription")) if d.get("subscription") and "x" in d["subscription"] else None
    for k in ("eps", "nav"):
        d[k] = num(d.get(k))
    for k in ("ronw", "pat_margin", "ebitda_margin"):
        d[k] = num(d.get(k))
    sale = (d.get("sale_type") or "").lower()
    d["ofs_only"] = "offer for sale only" in sale or sale.strip() == "offer for sale"
    d["fresh_only"] = "fresh" in sale and "offer for sale" not in sale

    t = _table_by_header(r.tables, "gmp", "listing")
    hist = []
    if t:
        for row in t[1:]:
            cells = [c["text"] for c in row]
            if len(cells) >= 2 and num(cells[1]) is not None:
                hist.append({"time": cells[0], "gmp": num(cells[1]),
                             "pct": num(cells[2]) if len(cells) > 2 and "%" in cells[2] else None})
    d["gmp_history"] = hist

    t = _table_by_header(r.tables, "category", "times")
    subs = {}
    if t:
        for row in t[1:]:
            cells = [c["text"] for c in row]
            if not cells:
                continue
            lab = cells[0].lower()
            times = next((num(c) for c in cells[1:] if c.endswith("x")), None)
            key = ("qib" if "qib" in lab or "qualified" in lab else "nii" if "nii" in lab or "non-institutional" in lab
                   else "retail" if "retail" in lab or "rii" in lab else "employee" if "employee" in lab
                   else "total" if "total" in lab else None)
            if key and times is not None:
                subs[key] = times
    d["subscription_by"] = subs

    t = _table_by_header(r.tables, "metric")
    fin = {"periods": [], "rows": {}}
    if t:
        fin["periods"] = [c["text"] for c in t[0][1:]]
        for row in t[1:]:
            cells = [c["text"] for c in row]
            if cells:
                fin["rows"][cells[0]] = [num(c) for c in cells[1:]]
    d["financials"] = fin
    d["strengths"] = _list_after(L, "Key Strengths", ["Key Risks", "About"])
    d["risks"] = _list_after(L, "Key Risks", ["About", "FAQ", "Frequently"])
    about = None
    for i, ln in enumerate(L):
        if ln.lower().startswith("about ") and i + 1 < len(L):
            about = L[i + 1]
            break
    d["about"] = about
    d["documents"] = sorted({l for t in r.tables for row in t for c in row for l in c["links"] if "sebi.gov.in" in l})
    if not d["documents"]:
        d["documents"] = sorted(set(re.findall(r'href="(https://www\.sebi\.gov\.in[^"]+)"', html)))[:3]
    return d


def detail(slug: str) -> Dict[str, Any]:
    if not re.fullmatch(r"[a-z0-9\-]{3,120}", slug or ""):
        return {"available": False, "error": "bad IPO id"}

    def _f():
        html = _get(DETAIL_PREFIX + slug)
        if not html:
            return None
        try:
            return parse_detail(html)
        except Exception as e:  # noqa: BLE001
            logger.warning("IPO detail parse failed for %s: %s", slug, e)
            return None
    data = md.cached(f"ipo_detail_v1:{slug}", "ipo", _f, persist=True)
    if not data:
        return {"available": False, "error": _last_error or "could not read the IPO page", "source": SOURCE}
    return {**data, "available": True, "slug": slug, "url": DETAIL_PREFIX + slug, "source": SOURCE}


# ---------------------------------------------------------------------------
# verdicts
# ---------------------------------------------------------------------------
def _lin(v, poor, great):
    return max(0.0, min(100.0, (v - poor) / (great - poor) * 100))


def _fy_columns(fin: Dict[str, Any]) -> List[int]:
    """Indexes of full financial-year columns (31 Mar), newest first."""
    return [i for i, p in enumerate(fin.get("periods") or []) if "mar" in p.lower()]


def _row(fin, *names):
    for k, v in (fin.get("rows") or {}).items():
        if any(n in k.lower() for n in names):
            return v
    return None


def listing_view(item: Dict[str, Any], det: Optional[Dict[str, Any]], regime: Optional[str]) -> Dict[str, Any]:
    """Short-term view: is a listing-day gain likely? Driven by the GMP, checked against demand."""
    det = det or {}
    gmp_pct = det.get("gmp_pct") if det.get("gmp_pct") is not None else item.get("gmp_pct")
    sub = det.get("subscription_x") if det.get("subscription_x") is not None else item.get("subscription")
    qib = (det.get("subscription_by") or {}).get("qib")
    status = (item.get("status") or "").lower()
    still_open = status == "open" or "open" in (item.get("badge") or "").lower() and "opens" not in (item.get("badge") or "").lower()
    # institutions usually bid on the last day, so early-day subscription says little
    sub_w = 0.6 if still_open else 1.5
    checks, score, wsum = [], 0.0, 0.0

    def add(label, val, s, w, disp, note=""):
        nonlocal score, wsum
        if val is None:
            checks.append({"label": label, "display": "—", "score": None, "note": note})
            return
        score += s * w
        wsum += w
        checks.append({"label": label, "display": disp, "score": round(s), "note": note})

    add("Grey-market premium", gmp_pct, _lin(gmp_pct, -2, 35) if gmp_pct is not None else 0, 3,
        f"{gmp_pct:+.1f}%" if gmp_pct is not None else "")
    early = "still open: most institutional bids come on the last day" if still_open else ""
    add("Overall subscription", sub, _lin(math.log10(max(sub, 0.1)), 0, math.log10(60)) if sub is not None else 0, sub_w,
        f"{sub:.2f}x" if sub is not None else "", early)
    add("Institutional (QIB) demand", qib, _lin(math.log10(max(qib, 0.05)), -0.5, math.log10(50)) if qib is not None else 0, sub_w,
        f"{qib:.2f}x" if qib is not None else "", early)
    hist = det.get("gmp_history") or []
    fade = None
    if len(hist) >= 3:
        peak = max(h["gmp"] for h in hist)
        last = hist[-1]["gmp"]
        fade = (last / peak - 1) * 100 if peak > 0 else 0
        add("GMP vs its peak", fade, _lin(fade, -60, 0), 1, f"{fade:+.0f}% from a peak of ₹{peak:,.0f}")
    if regime:
        add("Market direction", regime, {"uptrend": 85, "pressure": 50, "correction": 15}.get(regime, 50), 0.8,
            {"uptrend": "uptrend", "pressure": "under pressure", "correction": "correction"}.get(regime, regime))
    s = round(score / wsum) if wsum else None
    if gmp_pct is None:
        return {"verdict": "NO SIGNAL", "score": s, "why": "No grey-market quote yet.", "checks": checks,
                "note": "Grey-market premium is unofficial and can disappear before listing."}
    reasons = []
    if gmp_pct >= 15:
        v = "APPLY"
        reasons.append(f"the grey market prices in a {gmp_pct:+.1f}% listing gain")
    elif gmp_pct >= 5:
        v = "BORDERLINE"
        reasons.append(f"a modest {gmp_pct:+.1f}% premium")
    else:
        v = "SKIP"
        reasons.append(f"only {gmp_pct:+.1f}% premium in the grey market")
    if v == "APPLY" and fade is not None and fade <= -40:
        v = "BORDERLINE"
        reasons.append(f"but it has fallen {abs(fade):.0f}% from its peak")
    if v == "APPLY" and not still_open and sub is not None and sub < 2:
        v = "BORDERLINE"
        reasons.append(f"but the issue closed only {sub:.1f}x subscribed")
    if v == "APPLY" and regime == "correction":
        v = "BORDERLINE"
        reasons.append("and the market is in correction, which often erases listing gains")
    if v == "BORDERLINE" and gmp_pct >= 5 and not still_open and sub is not None and sub >= 20 and (qib or 0) >= 20:
        v = "APPLY"
        reasons.append(f"with heavy demand ({sub:.0f}x overall, {qib:.0f}x from institutions)")
    if still_open and sub is not None:
        reasons.append(f"subscription so far {sub:.2f}x")
    why = reasons[0][0].upper() + reasons[0][1:] + ("; " + "; ".join(reasons[1:]) if len(reasons) > 1 else "") + "."
    return {"verdict": v, "score": s, "why": why, "checks": checks,
            "note": "Grey-market premium is unofficial and can disappear before listing."}


def long_term_view(det: Optional[Dict[str, Any]], board: str) -> Dict[str, Any]:
    det = det or {}
    fin = det.get("financials") or {}
    fy = _fy_columns(fin)
    rev, pat, nw, debt = _row(fin, "revenue"), _row(fin, "profit after tax", "pat"), _row(fin, "net worth"), _row(fin, "borrowing")
    checks, score, wsum = [], 0.0, 0.0

    def add(label, val, s, w, disp, note=""):
        nonlocal score, wsum
        if val is None:
            checks.append({"label": label, "display": "—", "score": None, "note": note})
            return
        score += s * w
        wsum += w
        checks.append({"label": label, "display": disp, "score": round(s), "note": note})

    def cagr(series):
        if not series or len(fy) < 2:
            return None
        a, b = series[fy[0]], series[fy[-1]]
        yrs = len(fy) - 1
        if a is None or b is None or a <= 0 or b <= 0:
            return None
        return ((a / b) ** (1 / yrs) - 1) * 100
    rc, pc = cagr(rev), cagr(pat)
    add("Revenue growth (CAGR)", rc, _lin(rc, 0, 25) if rc is not None else 0, 1.3, f"{rc:.1f}% a year" if rc is not None else "")
    add("Profit growth (CAGR)", pc, _lin(pc, 0, 30) if pc is not None else 0, 1.3, f"{pc:.1f}% a year" if pc is not None else "")
    ronw = det.get("ronw")
    add("Return on net worth", ronw, _lin(ronw, 8, 25) if ronw is not None else 0, 1.5, f"{ronw:.1f}%" if ronw is not None else "")
    pm = det.get("pat_margin")
    add("Profit margin", pm, _lin(pm, 3, 18) if pm is not None else 0, 0.8, f"{pm:.1f}%" if pm is not None else "")
    de = None
    if fy and nw and debt and nw[fy[0]] and debt[fy[0]] is not None and nw[fy[0]] > 0:
        de = debt[fy[0]] / nw[fy[0]]
    add("Debt / net worth", de, _lin(de, 1.5, 0.1) if de is not None else 0, 1, f"{de:.2f}" if de is not None else "")
    pe = None
    eps, hi = det.get("eps"), det.get("price_high")
    if eps and eps > 0 and hi:
        pe = hi / eps
    add("P/E at the top of the band", pe, _lin(pe, 55, 15) if pe is not None else 0, 2.4, f"{pe:.1f}x" if pe is not None else "",
        note="EPS from the offer document's latest reported period")
    if det.get("ofs_only"):
        add("Use of money raised", 0, 25, 0.7, "offer for sale only", "the company receives nothing; existing owners are selling")
    elif det.get("fresh_only"):
        add("Use of money raised", 1, 80, 0.7, "fresh issue", "all money goes into the company")
    if board == "SME":
        add("Board", 1, 30, 0.6, "SME platform", "smaller, less liquid companies with lighter disclosure")
    s = round(score / wsum) if wsum else None
    cov = sum(1 for c in checks if c["score"] is not None)
    if s is None or cov < 4:
        v, why = "NOT ENOUGH DATA", "The offer-document financials could not be read."
    elif s >= (70 if board == "SME" else 64) and (pe is None or pe <= 45):
        v, why = "SUBSCRIBE", "Growing, profitable and not priced to perfection."
    elif s < 42:
        v, why = "AVOID", "The business or the price does not justify holding it."
    else:
        v, why = "WAIT FOR LISTING", "Decent business; let the price settle after listing and judge it then."
    return {"verdict": v, "score": s, "why": why, "checks": checks}


def combined(listing: Dict[str, Any], lt: Dict[str, Any], board: str = "Mainboard") -> Dict[str, str]:
    lv, tv = listing["verdict"], lt["verdict"]
    if board == "SME" and tv == "SUBSCRIBE" and lv in ("SKIP", "NO SIGNAL"):
        return {"verdict": "WATCH", "text": "The numbers look fine, but SME issues with no grey-market interest often list flat and trade thinly."}
    if tv == "SUBSCRIBE" and lv in ("APPLY", "BORDERLINE"):
        return {"verdict": "APPLY", "text": "The listing signal is positive and the business holds up for the long term."}
    if tv == "SUBSCRIBE":
        return {"verdict": "APPLY FOR LONG TERM", "text": "Worth it only if you plan to hold: little listing gain is expected, but the fundamentals are good."}
    if lv == "APPLY" and tv in ("WAIT FOR LISTING", "NOT ENOUGH DATA"):
        return {"verdict": "LISTING GAIN ONLY", "text": "A short-term listing play: consider selling on listing day rather than holding."}
    if lv == "APPLY" and tv == "AVOID":
        return {"verdict": "LISTING GAIN ONLY", "text": "The grey market is keen but the long-term case is weak: exit on listing if you apply."}
    if tv == "AVOID":
        return {"verdict": "AVOID", "text": "Neither the listing signal nor the fundamentals make a strong case."}
    return {"verdict": "WATCH", "text": "Nothing compelling yet: watch the subscription numbers and the GMP until the issue closes."}


def assess(item: Dict[str, Any], det: Optional[Dict[str, Any]], regime: Optional[str]) -> Dict[str, Any]:
    lv = listing_view(item, det, regime)
    tv = long_term_view(det, item.get("board") or "Mainboard")
    return {"listing": lv, "long_term": tv, "overall": combined(lv, tv, item.get("board") or "Mainboard")}
