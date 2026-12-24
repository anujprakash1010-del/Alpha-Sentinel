"""Make tests run offline: swap in the fake yfinance and NSE layer before app modules import."""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

os.environ.setdefault("ALPHA_DATA_DIR", tempfile.mkdtemp(prefix="alpha_test_"))

if os.getenv("ALPHA_LIVE_TESTS") != "1":
    import fake_yf  # noqa: E402
    sys.modules["yfinance"] = fake_yf

    import market_data  # noqa: E402

    import nse_data  # noqa: E402

    def _fake_gov(symbol):
        if symbol.upper() == "PLEDGED":
            return {"available": True, "promoter_pct": 55.0, "pledge_pct": 28.0, "links": nse_data.filing_links(symbol)}
        return {"available": True, "promoter_pct": 50.3, "promoter_change_yoy": -0.4, "pledge_pct": 0.0,
                "shareholding": [{"date": "30-SEP-2026", "promoter_pct": 50.3, "public_pct": 49.7}],
                "links": nse_data.filing_links(symbol)}
    nse_data.get_governance = _fake_gov


import pytest  # noqa: E402


@pytest.fixture
def client():
    import app as app_module
    app_module.init_db()
    from cache import init_cache_db
    init_cache_db()
    return app_module.app.test_client()
