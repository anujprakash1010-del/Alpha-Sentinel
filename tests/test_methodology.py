"""The Sentinel Rating: pillars, fair value, gates, verdicts, forensics, IPO parsing."""
from pathlib import Path

import data_sources as ds
import forensics
import ipo
import methodology as m

HERE = Path(__file__).parent


def _bundle(**over):
    """A strong, cheap, rising company with clean governance."""
    b = {
        "symbol": "TEST", "name": "Test Ltd", "sector": "Industrials", "industry": "Specialty Industrial Machinery",
        "is_financial": False,
        "price": {"live": 100.0},
        "ratios": {"roe": 24, "roce": 28, "net_margin": 14, "cfo_to_pat": 1.1, "revenue_growth": 18,
                   "revenue_cagr_3y": 17, "eps_growth": 22, "debt_to_equity": 0.2, "interest_coverage": 12,
                   "current_ratio": 1.8},
        "valuation": {"pe": 16, "ev_ebitda": 10, "pb": 3, "div_yield": 1.2, "beta": 1.0},
        "per_share": {"eps_ttm": 6.25, "bvps": 33, "shares": 1e8, "ebitda": 1.5e9, "total_debt": 1e8,
                      "total_cash": 3e8, "fcf_ps": 4.0, "earnings_growth_fwd": 0.18},
        "technicals": {"ret_1y": 35, "ret_1m": 3, "ret_6m": 18, "pct_from_high": -3, "price_vs_sma200": 10,
                       "rsi14": 62, "trend": "bullish", "volatility_ann": 22, "max_drawdown_1y": -14, "sma200": 90},
        "analyst": {"upside_pct": 18, "buy_pct": 80, "target_mean": 118, "num_analysts": 8},
        "estimates": {"eps_revisions": {"0y": {"upLast30days": 4, "downLast30days": 0}},
                      "eps_trend": {"0y": {"current": 6.6, "90daysAgo": 6.2}}},
        "news": {"total": 4, "positive": 2, "negative": 0},
        "governance": {"pledge_pct": 0.0, "promoter_change_yoy": 0.5},
        "esg": {}, "management": {},
        "forensics": {"piotroski": {"available": True, "score": 8}, "altman": {"available": True, "z": 4.2, "zone": "safe"},
                      "beneish": {"available": True, "m": -2.6, "flag": False},
                      "history": {"roe_min": 20, "q_rev_yoy": 16, "q_pat_yoy": 24, "q_pat_yoy_prev": 18, "margin_stdev": 1.2}},
        "peers": [{"pe": 22, "roe": 15, "ev_ebitda": 14, "net_margin": 9, "rev_growth": 10, "de": 0.6},
                  {"pe": 25, "roe": 14, "ev_ebitda": 15, "net_margin": 8, "rev_growth": 9, "de": 0.8},
                  {"pe": 19, "roe": 17, "ev_ebitda": 12, "net_margin": 11, "rev_growth": 12, "de": 0.4}],
        "macro": {"available": True, "regime": {"state": "uptrend", "tilt": 1, "label": "Confirmed uptrend"},
                  "nifty": {"ret_6m": 6, "ret_1y": 10}, "sector": {"key": "infra", "name": "NIFTY Infrastructure",
                  "rank": 2, "of": 14, "rel_3m": 4}, "impacts": [], "vix": {"last": 13}},
    }
    for k, v in over.items():
        b[k] = v
    return b


def test_strong_company_is_a_buy_with_all_tests_passed():
    a = m.evaluate(_bundle())
    d = a["decision"]
    assert d["verdict"] == "BUY", d
    assert all(t["passed"] for t in d["decision_path"])
    assert a["fair_value"]["available"] and a["fair_value"]["value"] > 100
    assert set(a["pillars"]) == set(m.PILLARS)
    for p in a["pillars"].values():
        assert p["score"] is None or 0 <= p["score"] <= 100


def test_pledge_is_a_hard_flag_that_blocks_buy():
    a = m.evaluate(_bundle(governance={"pledge_pct": 28.0, "promoter_change_yoy": 0.0}))
    assert a["decision"]["verdict"] != "BUY"
    assert any(f["level"] == "hard" for f in a["decision"]["red_flags"])
    assert a["verdict"]["gate"]["status"] == "tripped"


def test_expensive_quality_waits_for_a_price():
    b = _bundle(valuation={"pe": 95, "ev_ebitda": 60, "pb": 20, "div_yield": 0.1, "beta": 1.0},
                price={"live": 400.0}, analyst={"upside_pct": -12, "buy_pct": 40, "target_mean": 350, "num_analysts": 8})
    a = m.evaluate(b)
    assert a["decision"]["verdict"] == "WATCH"
    assert any("buy below" in w for w in a["decision"]["what_would_change"])


def test_weak_falling_company_is_a_sell():
    b = _bundle(ratios={"roe": 3, "roce": 4, "net_margin": 1, "cfo_to_pat": 0.3, "revenue_growth": -8, "revenue_cagr_3y": -3,
                        "eps_growth": -30, "debt_to_equity": 2.4, "interest_coverage": 1.2, "current_ratio": 0.7},
                technicals={"ret_1y": -40, "ret_1m": -6, "ret_6m": -25, "pct_from_high": -45, "price_vs_sma200": -18,
                            "rsi14": 31, "trend": "bearish", "volatility_ann": 48, "max_drawdown_1y": -50},
                valuation={"pe": 70, "ev_ebitda": 30, "pb": 4, "beta": 1.4},
                analyst={"upside_pct": -5, "buy_pct": 20},
                estimates={"eps_revisions": {"0y": {"upLast30days": 0, "downLast30days": 5}}},
                forensics={"piotroski": {"available": True, "score": 2}, "altman": {"available": True, "z": 0.8, "zone": "distress"},
                           "history": {}})
    a = m.evaluate(b)
    assert a["decision"]["verdict"] == "SELL"


def test_missing_data_is_skipped_not_assumed():
    a = m.evaluate({"price": {}, "ratios": {}, "valuation": {}, "technicals": {}, "governance": {}, "macro": {}})
    assert a["pillars"]["quality"]["score"] is None
    assert a["decision"]["data_coverage"] < 0.2
    assert all(x["status"] == "untested" for x in a["pillars"]["quality"]["metrics"])


def test_peer_percentile_changes_the_score():
    hi = m.Pillar("quality")
    hi.add("ROE", 20, poor=8, great=22, peers=[10, 11, 12])
    lo = m.Pillar("quality")
    lo.add("ROE", 20, poor=8, great=22, peers=[30, 31, 32])
    assert hi.result()["score"] > lo.result()["score"]


def test_forensics_on_statements():
    d = ds.fetch_complete_stock_data("TCS")
    f = d["forensics"]
    assert f["available"]
    assert f["piotroski"]["available"] and 0 <= f["piotroski"]["score"] <= 9
    assert "zone" in f["altman"] or f["altman"]["available"] is False


def test_altman_zones():
    stm = {"income_annual": {"items": {"EBIT": [20.0]}},
           "balance_annual": {"items": {"TotalAssets": [100.0], "CurrentAssets": [50.0], "CurrentLiabilities": [20.0],
                                        "RetainedEarnings": [40.0], "StockholdersEquity": [60.0],
                                        "TotalLiabilitiesNetMinorityInterest": [40.0]}}}
    z = forensics.altman_z(stm)
    assert z["available"] and z["zone"] == "safe"


def test_ipo_list_and_detail_parsing():
    items = ipo.parse_list((HERE / "fixture_ipo_list.html").read_text(), "Mainboard")
    names = [i["name"] for i in items]
    assert "Carlsberg India" in names
    c = next(i for i in items if i["name"] == "Carlsberg India")
    assert c["price_high"] == 425 and c["gmp"] == 90 and abs(c["gmp_pct"] - 21.18) < 0.01
    det = ipo.parse_detail((HERE / "fixture_ipo_detail.html").read_text())
    assert det["name"] == "Carlsberg India"
    assert det["ofs_only"] is True
    assert det["subscription_by"]["qib"] == 0.22
    assert len(det["gmp_history"]) >= 10
    assert det["financials"]["rows"]["Profit After Tax"][1] == 534.51
    a = ipo.assess(c, det, "uptrend")
    assert a["listing"]["verdict"] == "APPLY"
    assert a["long_term"]["verdict"] in ("SUBSCRIBE", "WAIT FOR LISTING")
    assert a["overall"]["verdict"]


def test_statements_are_sliced_without_look_ahead():
    import backtest
    from datetime import date
    st = {"income_annual": {"periods": ["2026-03-31", "2025-03-31"], "items": {"NetIncome": [2.0, 1.0]}}}
    # 31 Mar 2026 results are not public until mid-June 2026
    assert backtest.slice_stmts(st, date(2026, 5, 1))["income_annual"]["items"]["NetIncome"] == [1.0]
    assert backtest.slice_stmts(st, date(2026, 7, 1))["income_annual"]["items"]["NetIncome"] == [2.0, 1.0]
    assert backtest.slice_stmts(st, date(2025, 4, 1))["income_annual"]["items"] == {}


def test_backtest_runs_offline():
    import backtest
    import fake_yf

    def dl(symbols, period="10y"):
        out = {}
        for s in symbols:
            df = fake_yf._bars(s, 520)
            df.index = df.index.tz_localize(None)
            out[s] = df
        return out
    backtest._download = dl
    r = backtest.run(limit=12, start="2026-03-01")
    assert r["meta"]["rebalances"] >= 5
    assert "all" in r["eras"] and r["eras"]["all"]["rows"] > 20
