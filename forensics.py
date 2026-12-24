"""Alpha Sentinel - accounting forensics from the reported statements.

Three published, peer-reviewed checks plus a few multi-year consistency
measures. Every check is computed only when its inputs exist; a missing line
item is reported as "not tested", never assumed.

* Piotroski F-score (Piotroski 2000): nine pass/fail tests of profitability,
  leverage/liquidity and operating efficiency. 7-9 strong, 0-2 weak.
  Shown to work on Indian stocks too (ISB, Indian School of Business study).
* Altman Z''-score, emerging-market form (Altman 2005), for non-financial
  companies:  Z'' = 6.56 X1 + 3.26 X2 + 6.72 X3 + 1.05 X4
  X1 = working capital / total assets, X2 = retained earnings / total assets,
  X3 = EBIT / total assets, X4 = book equity / total liabilities.
  Safe above 2.6, grey zone 1.1-2.6, distress below 1.1.
* Beneish M-score (Beneish 1999, 8 variables): earnings-manipulation screen.
  Above -1.78 = elevated risk. Needs receivables, COGS, SG&A, depreciation
  and PP&E, which Yahoo does not always carry for Indian companies.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional


def _items(stmts: Dict[str, Any], key: str) -> Dict[str, List[Optional[float]]]:
    return (stmts.get(key) or {}).get("items", {}) or {}


def _get(items: Dict[str, List[Optional[float]]], keys: List[str], i: int = 0) -> Optional[float]:
    for k in keys:
        vals = items.get(k)
        if vals and len(vals) > i and vals[i] is not None:
            return vals[i]
    return None


def _div(a: Optional[float], b: Optional[float]) -> Optional[float]:
    if a is None or b is None or b == 0:
        return None
    return a / b


REV = ["TotalRevenue", "OperatingRevenue"]
PAT = ["NetIncomeCommonStockholders", "NetIncome", "NetIncomeContinuousOperations"]
ASSETS = ["TotalAssets"]
CFO = ["OperatingCashFlow", "CashFlowFromContinuingOperatingActivities"]
LTD = ["LongTermDebt", "LongTermDebtAndCapitalLeaseObligation", "TotalDebt"]
CA = ["CurrentAssets"]
CL = ["CurrentLiabilities"]
SHARES = ["OrdinarySharesNumber", "ShareIssued", "DilutedAverageShares", "BasicAverageShares"]
GP = ["GrossProfit"]
COGS = ["CostOfRevenue", "ReconciledCostOfRevenue"]
EBIT = ["EBIT", "OperatingIncome"]
EQUITY = ["StockholdersEquity", "CommonStockEquity"]
TL = ["TotalLiabilitiesNetMinorityInterest", "TotalLiabilities"]
RE = ["RetainedEarnings"]
AR = ["AccountsReceivable", "Receivables", "GrossAccountsReceivable"]
SGA = ["SellingGeneralAndAdministration", "SellingAndMarketingExpense"]
DEP = ["ReconciledDepreciation", "DepreciationAndAmortization", "DepreciationAmortizationDepletion"]
PPE = ["NetPPE", "GrossPPE"]
SEC = ["AvailableForSaleSecurities", "InvestmentsAndAdvances", "LongTermEquityInvestment"]


def piotroski(stmts: Dict[str, Any]) -> Dict[str, Any]:
    inc, bal, cf = _items(stmts, "income_annual"), _items(stmts, "balance_annual"), _items(stmts, "cashflow_annual")
    ni0, ni1 = _get(inc, PAT, 0), _get(inc, PAT, 1)
    ta0, ta1, ta2 = _get(bal, ASSETS, 0), _get(bal, ASSETS, 1), _get(bal, ASSETS, 2)
    cfo0 = _get(cf, CFO, 0)
    roa0 = _div(ni0, ta1 or ta0)
    roa1 = _div(ni1, ta2 or ta1)
    ltd0, ltd1 = _get(bal, LTD, 0), _get(bal, LTD, 1)
    cr0 = _div(_get(bal, CA, 0), _get(bal, CL, 0))
    cr1 = _div(_get(bal, CA, 1), _get(bal, CL, 1))
    sh0, sh1 = _get(bal, SHARES, 0) or _get(inc, SHARES, 0), _get(bal, SHARES, 1) or _get(inc, SHARES, 1)
    rev0, rev1 = _get(inc, REV, 0), _get(inc, REV, 1)
    gm0, gm1 = _div(_get(inc, GP, 0), rev0), _div(_get(inc, GP, 1), rev1)
    at0, at1 = _div(rev0, ta1 or ta0), _div(rev1, ta2 or ta1)

    tests = [
        ("Profitable (ROA > 0)", "profitability", roa0, lambda: roa0 > 0),
        ("Operating cash flow positive", "profitability", cfo0, lambda: cfo0 > 0),
        ("ROA improved year on year", "profitability", (roa0, roa1), lambda: roa0 > roa1),
        ("Cash flow exceeds profit (low accruals)", "profitability", (cfo0, ni0), lambda: cfo0 > ni0),
        ("Long-term debt / assets fell", "leverage", (ltd0, ltd1, ta0, ta1),
         lambda: (ltd0 / ta0) < (ltd1 / ta1) or (ltd0 == 0 and ltd1 == 0)),
        ("Current ratio improved", "leverage", (cr0, cr1), lambda: cr0 > cr1),
        ("No new shares issued", "leverage", (sh0, sh1), lambda: sh0 <= sh1 * 1.005),
        ("Gross margin improved", "efficiency", (gm0, gm1), lambda: gm0 > gm1),
        ("Asset turnover improved", "efficiency", (at0, at1), lambda: at0 > at1),
    ]
    checks, score, tested = [], 0, 0
    for name, group, inputs, fn in tests:
        vals = inputs if isinstance(inputs, tuple) else (inputs,)
        if any(v is None for v in vals) or (name.startswith("Long-term") and (not ta0 or not ta1)):
            checks.append({"test": name, "group": group, "passed": None})
            continue
        try:
            ok = bool(fn())
        except ZeroDivisionError:
            checks.append({"test": name, "group": group, "passed": None})
            continue
        tested += 1
        score += int(ok)
        checks.append({"test": name, "group": group, "passed": ok})
    if tested < 6:
        return {"available": False, "tested": tested, "checks": checks,
                "note": f"only {tested} of 9 tests had data"}
    # scale to a 9-point score when a test or two is missing, and say so
    scaled = round(score * 9 / tested, 1) if tested < 9 else score
    band = "strong" if scaled >= 7 else "weak" if scaled <= 3 else "average"
    return {"available": True, "score": scaled, "raw": score, "tested": tested, "band": band, "checks": checks}


def altman_z(stmts: Dict[str, Any]) -> Dict[str, Any]:
    inc, bal = _items(stmts, "income_annual"), _items(stmts, "balance_annual")
    ta = _get(bal, ASSETS)
    wc = None
    ca, cl = _get(bal, CA), _get(bal, CL)
    if ca is not None and cl is not None:
        wc = ca - cl
    re_ = _get(bal, RE)
    ebit = _get(inc, EBIT)
    eq, tl = _get(bal, EQUITY), _get(bal, TL)
    if tl is None and ta is not None and eq is not None:
        tl = ta - eq
    parts = {"X1 working capital / assets": _div(wc, ta), "X2 retained earnings / assets": _div(re_, ta),
             "X3 EBIT / assets": _div(ebit, ta), "X4 equity / liabilities": _div(eq, tl)}
    if parts["X2 retained earnings / assets"] is None and parts["X4 equity / liabilities"] is not None:
        # Yahoo often omits retained earnings for Indian filers; reserves are part of
        # equity, so approximate RE with equity less paid-up capital when available.
        cap = _get(bal, ["CommonStock", "CapitalStock"])
        if eq is not None and cap is not None:
            parts["X2 retained earnings / assets"] = _div(eq - cap, ta)
    if any(v is None for v in parts.values()):
        missing = [k.split(" ", 1)[1] for k, v in parts.items() if v is None]
        return {"available": False, "note": "missing " + ", ".join(missing)}
    x1, x2, x3, x4 = parts.values()
    z = 6.56 * x1 + 3.26 * x2 + 6.72 * x3 + 1.05 * x4
    zone = "safe" if z >= 2.6 else "grey" if z >= 1.1 else "distress"
    return {"available": True, "z": round(z, 2), "zone": zone,
            "parts": {k: round(v, 3) for k, v in parts.items()},
            "model": "Altman Z'' (emerging markets, non-financial companies)"}


def beneish_m(stmts: Dict[str, Any]) -> Dict[str, Any]:
    inc, bal, cf = _items(stmts, "income_annual"), _items(stmts, "balance_annual"), _items(stmts, "cashflow_annual")
    g = lambda items, keys, i: _get(items, keys, i)  # noqa: E731
    rev0, rev1 = g(inc, REV, 0), g(inc, REV, 1)
    ar0, ar1 = g(bal, AR, 0), g(bal, AR, 1)
    cogs0, cogs1 = g(inc, COGS, 0), g(inc, COGS, 1)
    ca0, ca1 = g(bal, CA, 0), g(bal, CA, 1)
    ppe0, ppe1 = g(bal, PPE, 0), g(bal, PPE, 1)
    ta0, ta1 = g(bal, ASSETS, 0), g(bal, ASSETS, 1)
    dep0, dep1 = g(cf, DEP, 0) or g(inc, DEP, 0), g(cf, DEP, 1) or g(inc, DEP, 1)
    sga0, sga1 = g(inc, SGA, 0), g(inc, SGA, 1)
    ni0, cfo0 = g(inc, PAT, 0), g(cf, CFO, 0)
    cl0, cl1 = g(bal, CL, 0), g(bal, CL, 1)
    ltd0, ltd1 = g(bal, LTD, 0), g(bal, LTD, 1)
    need = [rev0, rev1, ar0, ar1, cogs0, cogs1, ca0, ca1, ppe0, ppe1, ta0, ta1, dep0, dep1, sga0, sga1, ni0, cfo0, cl0, cl1]
    if any(v is None for v in need) or min(rev0, rev1, ta0, ta1) <= 0:
        return {"available": False, "note": "receivables, cost of revenue, SG&A or depreciation not reported in this feed"}
    try:
        dsri = (ar0 / rev0) / (ar1 / rev1)
        gm0, gm1 = (rev0 - cogs0) / rev0, (rev1 - cogs1) / rev1
        gmi = gm1 / gm0
        aqi = (1 - (ca0 + ppe0) / ta0) / (1 - (ca1 + ppe1) / ta1)
        sgi = rev0 / rev1
        depi = (dep1 / (dep1 + ppe1)) / (dep0 / (dep0 + ppe0))
        sgai = (sga0 / rev0) / (sga1 / rev1)
        tata = (ni0 - cfo0) / ta0
        lvgi = ((cl0 + (ltd0 or 0)) / ta0) / ((cl1 + (ltd1 or 0)) / ta1)
    except ZeroDivisionError:
        return {"available": False, "note": "a ratio had a zero base"}
    m = (-4.84 + 0.92 * dsri + 0.528 * gmi + 0.404 * aqi + 0.892 * sgi + 0.115 * depi
         - 0.172 * sgai + 4.679 * tata - 0.327 * lvgi)
    return {"available": True, "m": round(m, 2), "flag": m > -1.78,
            "parts": {"DSRI": round(dsri, 2), "GMI": round(gmi, 2), "AQI": round(aqi, 2), "SGI": round(sgi, 2),
                      "DEPI": round(depi, 2), "SGAI": round(sgai, 2), "TATA": round(tata, 3), "LVGI": round(lvgi, 2)}}


def history_metrics(stmts: Dict[str, Any]) -> Dict[str, Any]:
    """Multi-year consistency and the latest quarter (CAN SLIM 'C' and 'A')."""
    inc, bal = _items(stmts, "income_annual"), _items(stmts, "balance_annual")
    qinc = _items(stmts, "income_quarterly")
    out: Dict[str, Any] = {}
    roes = []
    for i in range(4):
        ni, eq = _get(inc, PAT, i), _get(bal, EQUITY, i)
        r = _div(ni, eq)
        if r is not None and eq and eq > 0:
            roes.append(round(r * 100, 1))
    if len(roes) >= 3:
        out["roe_history"] = roes
        out["roe_min"] = min(roes)
        out["roe_avg"] = round(sum(roes) / len(roes), 1)
    margins = []
    for i in range(4):
        m = _div(_get(inc, PAT, i), _get(inc, REV, i))
        if m is not None:
            margins.append(round(m * 100, 2))
    if len(margins) >= 3:
        out["margin_history"] = margins
        out["margin_stdev"] = round((sum((x - sum(margins) / len(margins)) ** 2 for x in margins) / len(margins)) ** 0.5, 2)
    ni0, ta0 = _get(inc, PAT, 0), _get(bal, ASSETS, 0)
    roa = _div(ni0, ta0)
    out["roa"] = round(roa * 100, 2) if roa is not None else None
    # latest quarter vs the same quarter a year earlier (yfinance gives up to 8 quarters)
    for label, keys in (("q_rev_yoy", REV), ("q_pat_yoy", PAT)):
        cur, base = _get(qinc, keys, 0), _get(qinc, keys, 4)
        out[label] = round((cur / base - 1) * 100, 1) if cur is not None and base and base > 0 else None
    # earnings acceleration: last quarter's YoY growth vs the quarter before
    c1, b1 = _get(qinc, PAT, 1), _get(qinc, PAT, 5)
    prev = (c1 / b1 - 1) * 100 if c1 is not None and b1 and b1 > 0 else None
    out["q_pat_yoy_prev"] = round(prev, 1) if prev is not None else None
    sh0 = _get(bal, SHARES, 0)
    sh2 = _get(bal, SHARES, 2)
    out["share_change_2y"] = round((sh0 / sh2 - 1) * 100, 2) if sh0 and sh2 else None
    return out


def run_all(stmts: Dict[str, Any], is_financial: bool) -> Dict[str, Any]:
    if not stmts:
        return {"available": False}
    out = {"available": True, "piotroski": piotroski(stmts), "history": history_metrics(stmts)}
    if is_financial:
        out["altman"] = {"available": False, "note": "not meaningful for banks, NBFCs and insurers"}
        out["beneish"] = {"available": False, "note": "not meaningful for banks, NBFCs and insurers"}
    else:
        out["altman"] = altman_z(stmts)
        out["beneish"] = beneish_m(stmts)
    return out
