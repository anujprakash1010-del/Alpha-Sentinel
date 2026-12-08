"""Alpha Sentinel Institutional Platform Integration & Unit Tests."""
import pytest
from app import app, init_db
from data_sources import (
    normalize_symbol,
    clean_display_symbol,
    fetch_complete_stock_data,
    fetch_market_indices,
    fetch_screener_data,
    fetch_portfolio_data,
    search_symbols,
)
from nse_universe import NSE_UNIVERSE, search_local, lookup_stock
from cache import init_cache_db, get_watchlist, add_to_watchlist, remove_from_watchlist
from scoring import (
    evaluate_deterministic,
    score_scout,
    score_technician,
    score_fundamentalist,
    score_newsdesk,
    score_esg_guardian,
    score_bull,
    score_bear,
    judge_verdict,
    verify_grounding,
)
from engines.esg import ESGEngine, ManagementEngine, get_esg_and_management_bundle


@pytest.fixture
def client():
    app.config["TESTING"] = True
    init_db()
    with app.test_client() as client:
        yield client


def test_symbol_normalization():
    assert normalize_symbol("RELIANCE") == "RELIANCE.NS"
    assert normalize_symbol("TCS.BO") == "TCS.BO"
    assert normalize_symbol("^NSEI") == "^NSEI"
    assert clean_display_symbol("RELIANCE.NS") == "RELIANCE"


def test_market_indices():
    indices = fetch_market_indices()
    assert len(indices) >= 5
    symbols = [i["symbol"] for i in indices]
    assert "^NSEI" in symbols
    assert "^BSESN" in symbols


def test_screener_and_portfolio():
    screener = fetch_screener_data()
    # New format: dict with watchlist, discovery, cache_status
    assert "watchlist" in screener or "discovery" in screener or "cache_status" in screener

    port = fetch_portfolio_data()
    assert "positions" in port
    assert len(port["positions"]) > 0
    assert port["total_value"] > 0


def test_search_autocomplete():
    res = search_symbols("RELI")
    assert len(res) > 0
    assert res[0]["symbol"] == "RELIANCE"


def test_esg_engine_and_management():
    # Test TCS ESG & Mgmt Profile
    tcs_bundle = get_esg_and_management_bundle("TCS", sector="Technology")
    assert "esg" in tcs_bundle
    assert "management" in tcs_bundle
    esg = tcs_bundle["esg"]
    mgmt = tcs_bundle["management"]

    assert esg["esg_score"] >= 90
    assert esg["esg_grade"] == "AAA"
    assert "environmental" in esg["pillars"]
    assert "social" in esg["pillars"]
    assert "governance" in esg["pillars"]
    assert esg["pillars"]["governance"]["promoter_pledge_pct"] == 0.0
    assert esg["pillars"]["social"]["gender_diversity_pct"] > 30.0

    assert mgmt["mgmt_score"] >= 90
    assert mgmt["mgmt_grade"] == "Gold Standard"
    assert "capital_allocation_score" in mgmt["qualitative"]
    assert "promoter_integrity_score" in mgmt["qualitative"]
    assert "concall_transparency_score" in mgmt["qualitative"]
    assert "minority_shareholder_alignment_score" in mgmt["qualitative"]

    # Test Dynamic Synthesizer
    generic = get_esg_and_management_bundle("XYZCORP", sector="Energy")
    assert generic["esg"]["esg_score"] > 50
    assert generic["management"]["mgmt_score"] > 50


def test_deterministic_scoring_with_esg():
    stock = fetch_complete_stock_data("RELIANCE")
    assert "symbol" in stock
    assert "price" in stock
    assert "technicals" in stock
    assert "valuation" in stock
    assert "financials" in stock
    assert "esg" in stock
    assert "management" in stock

    res = evaluate_deterministic(stock)
    assert "scores" in res
    assert "verdict" in res
    assert "esg_guardian" in res["scores"]
    assert 0 <= res["scores"]["esg_guardian"]["score"] <= 100
    assert len(res["scores"]["esg_guardian"]["reasons"]) > 0
    assert res["verdict"]["verdict"] in ("BUY", "WATCH", "AVOID")
    assert 1 <= res["verdict"]["confidence"] <= 10


def test_governance_risk_gating():
    # Construct a security with strong technicals but compromised governance
    evidence = {
        "symbol": "RISKYCORP",
        "range_52w": {"position_pct": 92.0, "pct_from_high": -2.0},
        "technicals": {"rvol": 3.2, "trend": "bullish"},
        "esg": {
            "esg_score": 38,
            "esg_grade": "CCC",
            "pillars": {
                "environmental": {"score": 40},
                "social": {"score": 40},
                "governance": {"score": 32, "promoter_pledge_pct": 28.0}
            }
        },
        "management": {
            "mgmt_score": 40,
            "mgmt_grade": "Governance Red Flag",
            "qualitative": {
                "capital_allocation_score": 35,
                "governance_red_flags": ["Severe promoter share pledge of 28% and SEBI inquiry"]
            }
        }
    }

    scores = {
        "scout": {"score": 90, "reasons": ["Momentum high"]},
        "technician": {"score": 88, "reasons": ["Uptrend"]},
        "fundamentalist": {"score": 45, "reasons": ["Poor capital allocation"]},
        "newsdesk": {"score": 60, "reasons": ["Neutral news"]},
        "esg_guardian": score_esg_guardian(evidence),
        "bull": {"score": 85, "reasons": ["High momentum"]},
        "bear": {"score": 40, "reasons": ["Overbought"]},
    }

    verdict = judge_verdict(evidence, scores)
    # Despite Bull score = 85 and Net = +45, Governance Risk Gating MUST prevent BUY!
    assert verdict["verdict"] != "BUY"
    assert "Governance Gating Triggered" in verdict["rationale"]


def test_grounding_verifier():
    stock = fetch_complete_stock_data("TATAMOTORS")
    live_p = stock["price"]["live"]
    valid_text = f"Tata Motors live price is {live_p} with active volume."
    is_valid, ungrounded = verify_grounding(stock, valid_text)
    assert is_valid
    assert len(ungrounded) == 0


def test_flask_endpoints(client):
    # GET /
    resp = client.get("/")
    assert resp.status_code == 200
    assert b"ALPHA SENTINEL" in resp.data

    # GET /api/market/indices
    resp_ind = client.get("/api/market/indices")
    assert resp_ind.status_code == 200
    assert "indices" in resp_ind.get_json()

    # GET /api/screener
    resp_scr = client.get("/api/screener")
    assert resp_scr.status_code == 200
    scr_data = resp_scr.get_json()
    assert "cache_status" in scr_data

    # GET /api/portfolio
    resp_port = client.get("/api/portfolio")
    assert resp_port.status_code == 200
    assert "positions" in resp_port.get_json()

    # GET /api/stock/RELIANCE
    resp_stock = client.get("/api/stock/RELIANCE")
    assert resp_stock.status_code == 200
    data = resp_stock.get_json()
    assert data["symbol"] == "RELIANCE"
    assert "ai_analysis" in data
    assert "esg" in data
    assert "management" in data

    # GET /api/esg/TCS
    resp_esg = client.get("/api/esg/TCS")
    assert resp_esg.status_code == 200
    esg_resp = resp_esg.get_json()
    assert esg_resp["symbol"] == "TCS"
    assert "esg" in esg_resp
    assert "management" in esg_resp
    assert esg_resp["esg"]["esg_grade"] == "AAA"


def test_nse_universe_coverage():
    """Verify the NSE universe has 250+ stocks and key blue chips."""
    assert len(NSE_UNIVERSE) >= 250
    symbols = {s["symbol"] for s in NSE_UNIVERSE}
    # Every NIFTY 50 major must be present
    for must_have in ["RELIANCE", "TCS", "HDFCBANK", "INFY", "ITC", "TITAN", "WIPRO", "HAL"]:
        assert must_have in symbols, f"{must_have} missing from NSE universe"


def test_search_finds_titan_and_wipro():
    """Search must find stocks that were missing from the old 28-stock list."""
    titan = search_symbols("TITAN")
    assert len(titan) > 0
    assert titan[0]["symbol"] == "TITAN"

    wipro = search_symbols("WIPRO")
    assert len(wipro) > 0
    assert wipro[0]["symbol"] == "WIPRO"

    adani = search_symbols("ADANI")
    assert len(adani) >= 3  # ADANIENT, ADANIPORTS, ADANIGREEN at minimum


def test_watchlist_crud():
    """Test adding and removing stocks from watchlist."""
    init_cache_db()
    # Add
    ok = add_to_watchlist("TESTSTOCK")
    assert ok
    wl = get_watchlist()
    assert "TESTSTOCK" in wl

    # Remove
    ok = remove_from_watchlist("TESTSTOCK")
    assert ok
    wl = get_watchlist()
    assert "TESTSTOCK" not in wl

