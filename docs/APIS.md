# Alpha Sentinel — API Reference

This document details **all HTTP endpoints** exposed by the active Flask server (`app.py`, default `http://127.0.0.1:5050`), the **WS01 Foundation blueprint routes** (`api/`), and the **external APIs** consumed by the backend.

---

## 1. Active Flask Server Endpoints (`app.py`)

Base URL: `http://127.0.0.1:5050` (configurable via `PORT` environment variable).

### Frontend & Static Assets

| Method | Path | Description | Response Type |
|---|---|---|---|
| `GET` | `/` | Serves the single-page workstation UI (`dashboard.html`). | `text/html` |
| `GET` | `/logo.svg` | Serves brand vector logo (`logo.svg`). | `image/svg+xml` |
| `GET` | `/logo.png` | Serves brand PNG logo (`logo.png`). | `image/png` |
| `GET` | `/logo_icon.png` | Serves compact brand icon (`logo_icon.png`). | `image/png` |
| `GET` | `/intro.mp4`, `/Create_a_second_cinem.mp4` | Serves startup sequence video (`Create_a_second_cinem.mp4`). | `video/mp4` |

---

### Stock Research & Analysis

#### `GET /api/stock/<symbol>`
Fetches complete real-time market data, computes technical indicators, attaches SEBI BRSR ESG & Management intelligence, runs the 8-agent debate engine (`evaluate_stock` with `prefer_llm=True`), and persists an audit record in `alpha_sentinel_audit.db`.

- **Path Parameters**:
  - `symbol` (`string`): NSE/BSE ticker (e.g., `RELIANCE`, `TCS`, `TATAMOTORS`, `ZOMATO`, `RELIANCE.NS`).
- **Query Parameters**:
  - `tf` (`string`, optional, default `"1y"`): Chart timeframe (`1d`, `5d`, `1m`, `3m`, `6m`, `1y`, `5y`).
- **Example**:
  ```bash
  curl "http://127.0.0.1:5050/api/stock/RELIANCE?tf=1y"
  ```
- **Response (`200 OK`)**:
  ```json
  {
    "symbol": "RELIANCE",
    "ticker": "RELIANCE.NS",
    "name": "Reliance Industries Ltd",
    "sector": "Energy",
    "cap_segment": "Large",
    "operations_summary": "...",
    "profile": {
      "summary": "...",
      "employees": 347362,
      "city": "Mumbai",
      "country": "India",
      "website": "https://www.ril.com",
      "exchange": "NSI"
    },
    "price": {
      "live": 1313.4,
      "day_change": 8.4,
      "day_change_pct": 0.64,
      "prev_close": 1305.0,
      "day_open": 1308.0,
      "day_high": 1320.5,
      "day_low": 1302.0,
      "volume": 12500000
    },
    "range_52w": {
      "high": 1608.8,
      "low": 1115.0,
      "position_pct": 40.2,
      "pct_from_high": -18.35
    },
    "valuation": {
      "pe": 24.8,
      "pb": 2.1,
      "ev_ebitda": 14.2,
      "ev_sales": 2.3,
      "market_cap_str": "₹17.75T",
      "beta": 1.05,
      "div_yield": 0.4,
      "roe": 9.5,
      "roce": 7.2,
      "matrix": [
        {
          "metric": "P/E (TTM)",
          "company": "24.8x",
          "peer_avg": "19.1x",
          "sector_avg": "18.2x",
          "status": "Premium"
        }
      ]
    },
    "technicals": {
      "ohlc": [
        {
          "time": "2025-01-15",
          "open": 1280.0,
          "high": 1295.0,
          "low": 1272.5,
          "close": 1290.1,
          "volume": 9500000,
          "sma20": 1275.4,
          "sma50": 1260.2
        }
      ],
      "rsi14": 58.4,
      "rvol": 1.32,
      "trend": "bullish",
      "price_vs_sma20": 1.8,
      "price_vs_sma50": 3.2,
      "window_return": 11.4,
      "day_range_pos": 61.6
    },
    "financials": [
      {
        "metric": "Revenue",
        "fy1": "₹9,64,693 Cr",
        "fy1_label": "FY25",
        "fy2": "₹9,01,064 Cr",
        "fy2_label": "FY24",
        "fy3": "₹8,77,835 Cr",
        "fy3_label": "FY23",
        "fy4": "₹7,21,634 Cr",
        "fy4_label": "FY22",
        "yoy": "+7.1%"
      }
    ],
    "analyst": {
      "consensus": "BUY",
      "num_analysts": 35,
      "target_mean": 1510.0,
      "target_high": 1750.0,
      "target_low": 1250.0,
      "upside_pct": 14.97,
      "buy_pct": 78,
      "hold_pct": 16,
      "sell_pct": 6
    },
    "news": {
      "total": 10,
      "positive": 5,
      "negative": 2,
      "neutral": 3,
      "recent": [
        {
          "time": "16:20",
          "publisher": "Reuters",
          "title": "...",
          "sentiment": "positive",
          "ticker": "RELIANCE",
          "url": "https://..."
        }
      ]
    },
    "esg": {
      "symbol": "RELIANCE",
      "esg_score": 82,
      "esg_grade": "A",
      "pillars": { "environmental": {}, "social": {}, "governance": {} },
      "data_source": "SEBI BRSR Core Annual Filing & Statutory Disclosures",
      "is_verified": true
    },
    "management": {
      "symbol": "RELIANCE",
      "mgmt_score": 88,
      "mgmt_grade": "High Quality",
      "qualitative": {},
      "is_verified": true
    },
    "ai_analysis": {
      "scores": {
        "scout": { "score": 60, "reasons": ["..."] },
        "technician": { "score": 77, "reasons": ["..."] },
        "fundamentalist": { "score": 70, "reasons": ["..."] },
        "newsdesk": { "score": 71, "reasons": ["..."] },
        "esg_guardian": { "score": 76, "reasons": ["..."] },
        "bull": { "score": 65, "reasons": ["..."] },
        "bear": { "score": 25, "reasons": ["..."] }
      },
      "verdict": {
        "winner": "Bull",
        "verdict": "BUY",
        "confidence": 7,
        "rationale": "...",
        "key_catalyst": "...",
        "bull_score": 65,
        "bear_score": 25,
        "net": 40,
        "engine": "deterministic"
      }
    },
    "data_gaps": []
  }
  ```

---

#### `GET /api/stock/<symbol>/history`
Lightweight timeframe switcher endpoint. Fetches OHLCV and recalculates technical series (`SMA20`, `SMA50`, `RSI14`, `RVOL`) without re-running financials, ESG, or AI debate.

- **Query Parameters**: `tf` (`1d`, `5d`, `1m`, `3m`, `6m`, `1y`, `5y`; default `1y`).
- **Response (`200 OK`)**:
  ```json
  {
    "symbol": "RELIANCE",
    "timeframe": "3m",
    "technicals": {
      "ohlc": [...],
      "rsi14": 58.4,
      "rvol": 1.15,
      "trend": "bullish",
      "price_vs_sma20": 1.2,
      "price_vs_sma50": 2.9,
      "window_return": 5.4,
      "day_range_pos": 60.0
    }
  }
  ```

---

#### `GET /api/esg/<symbol>`
Returns the SEBI BRSR ESG pillar breakdown and qualitative management dossier for any equity.

- **Response (`200 OK`)**:
  ```json
  {
    "symbol": "TCS",
    "timestamp": "08 Dec 2026, 10:05:00 IST",
    "esg": {
      "symbol": "TCS",
      "esg_score": 92,
      "esg_grade": "AAA",
      "pillars": { "environmental": {...}, "social": {...}, "governance": {...} },
      "data_source": "SEBI BRSR Core Annual Filing & Statutory Disclosures",
      "is_verified": true
    },
    "management": {
      "symbol": "TCS",
      "mgmt_score": 95,
      "mgmt_grade": "Gold Standard",
      "qualitative": {
        "capital_allocation_score": 96,
        "promoter_integrity_score": 98,
        "concall_transparency_score": 92,
        "minority_shareholder_alignment_score": 95,
        "key_strengths": [...],
        "governance_red_flags": []
      },
      "is_verified": true
    }
  }
  ```

---

#### `POST /api/analyze/<symbol>`
Triggers an on-demand full stock fetch + multi-agent debate (`evaluate_stock(data, prefer_llm=True)`) without writing to `security_audits` and returns just the analysis envelope.

- **Response (`200 OK`)**:
  ```json
  {
    "symbol": "INFY",
    "analysis": {
      "scores": { ... },
      "verdict": { ... }
    },
    "timestamp": "08 Dec 2026, 10:05:00 IST"
  }
  ```

---

### Markets, Search, Screener & Portfolio

#### `GET /api/market/indices`
Fetches live values and daily % changes for Indian benchmarks and macro tickers (`^NSEI`, `^BSESN`, `^NSEBANK`, `USDINR=X`, `^INDIAVIX`, `CL=F`).

- **Response (`200 OK`)**:
  ```json
  {
    "timestamp": "08 Dec 2026, 10:05:00 IST",
    "indices": [
      { "symbol": "^NSEI", "name": "NIFTY 50", "price": 25182.45, "change_pct": 0.84 },
      { "symbol": "^BSESN", "name": "SENSEX", "price": 82391.10, "change_pct": 0.71 },
      { "symbol": "^NSEBANK", "name": "BANK NIFTY", "price": 57231.60, "change_pct": 1.12 },
      { "symbol": "USDINR=X", "name": "USD/INR", "price": 87.42, "change_pct": -0.14 },
      { "symbol": "^INDIAVIX", "name": "INDIA VIX", "price": 13.21, "change_pct": -2.31 },
      { "symbol": "CL=F", "name": "CRUDE OIL", "price": 74.80, "change_pct": -0.45 }
    ]
  }
  ```

---

#### `GET /api/search?q=<query>`
Autocomplete search across the 277-stock local `NSE_UNIVERSE`, falling back to live `yf.Search()` if fewer than 5 local matches are found (for `len(q) >= 2`).

- **Query Parameters**: `q` (`string`, optional; empty returns top 10 entries of `NSE_UNIVERSE`).
- **Response (`200 OK`)**:
  ```json
  {
    "results": [
      { "symbol": "RELIANCE", "name": "Reliance Industries Ltd", "sector": "Energy", "cap": "Large" }
    ]
  }
  ```

---

#### `GET /api/screener`
Serves screener records from the 15-minute SQLite `price_cache.db` (zero live Yahoo Finance calls on request).

- **Response (`200 OK`)**:
  ```json
  {
    "watchlist": [
      {
        "symbol": "RELIANCE",
        "name": "Reliance Industries Ltd",
        "sector": "Energy",
        "cap": "Large",
        "section": "watchlist",
        "price": 1313.4,
        "change_pct": 0.64,
        "volume_str": "12.5M",
        "market_cap_str": "₹17.75T",
        "pe": 24.8,
        "pb": 2.1,
        "day_high": 1320.5,
        "day_low": 1302.0,
        "hi_52w": 1608.8,
        "lo_52w": 1115.0,
        "trend": "+",
        "updated_at": "2026-12-08T09:56:25+05:30"
      }
    ],
    "discovery": [ "... up to 30 movers sorted by abs(change_pct) desc ..." ],
    "cache_status": {
      "cached_stocks": 50,
      "last_refresh": "2026-12-08T09:56:25+05:30",
      "refresh_interval_sec": 900
    }
  }
  ```

---

#### `GET /api/portfolio`
Returns the simulated 6-position institutional portfolio (`RELIANCE`, `TCS`, `HDFCBANK`, `BAJFINANCE`, `INFY`, `ITC`), valuing holdings against cached live prices (or `buy_price * 1.1` if cache is empty).

- **Response (`200 OK`)**:
  ```json
  {
    "positions": [
      {
        "symbol": "RELIANCE",
        "name": "Reliance Industries",
        "shares": 1500,
        "buy_price": 1280.0,
        "weight": 22.5,
        "sector": "Energy",
        "live_price": 1313.4,
        "cost": 1920000.0,
        "current_val": 1970100.0,
        "pnl": 50100.0,
        "pnl_pct": 2.61
      }
    ],
    "total_cost": 10042000.0,
    "total_value": 11046200.0,
    "total_pnl": 1004200.0,
    "total_pnl_pct": 10.0,
    "cash_balance": 1500000.0,
    "active_positions_count": 6
  }
  ```

---

### Watchlist Management & System Status

| Method | Path | Body / Params | Response (`200 OK` / `400`) |
|---|---|---|---|
| `GET` | `/api/watchlist` | None | `{"watchlist": ["RELIANCE", "TCS", ...]}` |
| `POST` | `/api/watchlist` | JSON `{"symbol": "TRENT"}` | `{"added": true, "symbol": "TRENT", "watchlist": [...]}` (`400` if `symbol` missing) |
| `DELETE` | `/api/watchlist/<symbol>` | Path `symbol` | `{"removed": true, "symbol": "TRENT", "watchlist": [...]}` |
| `GET` | `/api/status` | None | `{"brand": "ALPHA SENTINEL", "status": "OPERATIONAL", "market": "OPEN", "source": "LIVE NSE / YFINANCE", "engine": "ALPHA QUANT ENGINE", "timestamp": "...", "latency_ms": 38, "cache": {...}}` |

---

## 2. Scaffolded WS01 Blueprint Endpoints (`api/`)

Defined in `api/health.py` and `api/research.py` for the modular workstation refactor (not registered on `app.py` yet):

| Method | Path | Handler | Behavior |
|---|---|---|---|
| `GET` | `/api/health` | `api.health.health` | Returns `{"status": "ok", "service": "Stock Intelligence Platform", "version": "1.0.0"}` |
| `POST` | `/api/research/validate` | `api.research.validate` | Validates JSON body `{"symbol": "..."}` via `validate_research_request()` and returns normalized ticker (`RELIANCE.NS`) or `400` error |

---

## 3. External APIs Consumed

1. **Yahoo Finance (`yfinance` Python library)**
   - `yf.Ticker(sym).info` — Company profile, live/previous close prices, 52W high/low, P/E, P/B, EV/EBITDA, EV/Sales, ROE, ROA, Debt/Equity, analyst consensus & price targets.
   - `yf.Ticker(sym).history(period, interval)` — Historical OHLCV candlesticks (`1m`, `5m`, `1d`).
   - `yf.Ticker(sym).income_stmt` / `.financials` — Annual income statement items (Revenue, EBITDA, Net Income, Diluted EPS).
   - `yf.Ticker(sym).news` — Latest news articles (supports both `yfinance` v1 and v2 response shapes).
   - `yf.download(yf_symbols, period="5d")` & `yf.Ticker(sym).fast_info` — Batch 5-day OHLCV & fast valuation refresh in `cache.py`.
   - `yf.Search(query, max_results=8)` — Live NSE/BSE equity autocomplete fallback.

2. **Google Gemini API (`llm.py`)**
   - **Endpoint**: `POST https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_API_KEY}`
   - **Timeout**: `20s`
   - **Config**: `temperature: 0.2`, `responseMimeType: "application/json"`
   - **Optional**: Only called when `GEMINI_API_KEY` is non-empty; otherwise falls back automatically to `scoring.evaluate_deterministic()`.
