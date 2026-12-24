"""End-to-end tests for the data layer, scoring logic and HTTP API (offline)."""
import pytest

import data_sources as ds
import market_data as md
import scoring
from nse_universe import NSE_UNIVERSE, lookup_stock


# ---------------------------------------------------------------- symbols
def test_symbol_normalization_and_renames():
    assert md.normalize_symbol("reliance") == "RELIANCE.NS"
    assert md.normalize_symbol("RELIANCE.BO") == "RELIANCE.BO"
    assert md.normalize_symbol("ZOMATO") == "ETERNAL.NS"
    assert md.normalize_symbol("TATAMOTORS") == "TMPV.NS"
    assert md.normalize_symbol("^NSEI") == "^NSEI"
    assert md.display_symbol("ETERNAL.NS") == "ZOMATO"
    with pytest.raises(ValueError):
        md.normalize_symbol("  ")


def test_universe_unique_and_watchlists_valid():
    syms = [s["symbol"] for s in NSE_UNIVERSE]
    assert len(syms) == len(set(syms))
    assert lookup_stock("TATAMOTORS")["symbol"] == "TMPV"


# ---------------------------------------------------------------- indicators
def test_rsi_wilder_bounds_and_trend():
    up = [100 + i for i in range(40)]
    r = ds.rsi_wilder(up)
    assert r[-1] == 100.0
    mixed = [100 + (i % 2) * 2 for i in range(40)]
    assert 40 < ds.rsi_wilder(mixed)[-1] < 60


def test_rvol_excludes_partial_session():
    bars = [{"open": 1, "high": 1, "low": 1, "close": 1, "volume": 100} for _ in range(30)]
    bars[-1]["volume"] = 10       # today's half-filled bar
    bars[-2]["volume"] = 300      # last completed session
    t_open = ds.compute_technicals(bars, session_open=True)
    t_closed = ds.compute_technicals(bars, session_open=False)
    assert t_open["rvol"] == 3.0
    assert t_closed["rvol"] < 0.2


# ---------------------------------------------------------------- bundle
def test_bundle_has_no_invented_fields():
    d = ds.fetch_complete_stock_data("RELIANCE")
    assert d["price"]["live"] > 0
    assert d["analyst"]["buy_pct"] == round(22 / 31 * 100, 1)   # from real rating counts
    assert d["ratios"]["roce"] is not None                      # EBIT / capital employed
    assert d["valuation"]["matrix"][0]["peer_median"] is not None
    assert d["esg"]["available"] is True                        # curated profile
    assert d["governance"]["pledge_pct"] == 0.0
    assert "news" not in d["data_gaps"]


def test_unknown_symbol_raises():
    with pytest.raises(ds.SymbolNotFound):
        ds.fetch_complete_stock_data("NOSUCH")


def test_statements_all_three():
    f = ds.fetch_statements("TCS")
    for k in ("income_annual", "balance_annual", "cashflow_annual", "income_quarterly"):
        assert f[k]["available"] and f[k]["rows"]
    labels = [r["label"] for r in f["income_annual"]["rows"]]
    assert "Revenue" in labels and "Net Profit (PAT)" in labels
    assert f["income_annual"]["periods"][0] == "FY26"


def test_news_tone_whole_words():
    assert ds.headline_tone("Adani Enterprises steady")[0] == "neutral"   # 'rise' inside 'Enterprises'
    assert ds.headline_tone("Profit jumps, shares surge")[0] == "positive"
    assert ds.headline_tone("Stock falls on probe")[0] == "negative"


# ---------------------------------------------------------------- grounding
def test_grounding_rejects_invented_numbers():
    d = ds.fetch_complete_stock_data("RELIANCE")
    price = d["price"]["live"]
    ok, bad = scoring.verify_grounding(d, f"The stock trades at {price} with RSI {d['technicals']['rsi14']}.")
    assert ok, bad
    ok, bad = scoring.verify_grounding(d, "Target of 98765 implies big upside.")
    assert not ok and "98765" in bad


# ---------------------------------------------------------------- API
@pytest.fixture(scope="module")
def client():
    import app as app_module
    app_module.app.testing = True
    return app_module.app.test_client()


def test_api_stock_and_404(client):
    r = client.get("/api/stock/RELIANCE")
    assert r.status_code == 200
    j = r.get_json()
    assert j["ai_analysis"]["decision"]["verdict"] in ("BUY", "WATCH", "SELL")
    assert j["ai_analysis"]["pillars"]["quality"]["metrics"]
    assert client.get("/api/stock/NOSUCH").status_code == 404


def test_api_endpoints(client):
    assert client.get("/api/stock/TCS/financials").status_code == 200
    assert client.get("/api/stock/TCS/peers?add=INFY").get_json()["peers"]
    assert client.get("/api/stock/TCS/quote").get_json()["price"] > 0
    assert client.get("/api/stock/TCS/history?tf=1d").get_json()["ohlc"]
    assert client.get("/api/search?q=hdfc").get_json()["results"]
    assert client.get("/api/market/indices").status_code == 200
    assert client.get("/api/status").get_json()["brand"] == "ALPHA SENTINEL"


def test_watchlist_and_portfolio_crud(client):
    client.post("/api/watchlist", json={"symbol": "TRENT"})
    assert "TRENT" in client.get("/api/watchlist").get_json()["watchlist"]
    client.delete("/api/watchlist/TRENT")
    assert "TRENT" not in client.get("/api/watchlist").get_json()["watchlist"]
    p = client.post("/api/portfolio", json={"symbol": "TCS", "shares": 10, "avg_cost": 3000}).get_json()
    assert any(x["symbol"] == "TCS" for x in p["positions"])
    assert client.post("/api/portfolio", json={"symbol": "TCS", "shares": -1, "avg_cost": 1}).status_code == 400
    client.delete("/api/portfolio/TCS")
