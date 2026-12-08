# Alpha Sentinel — Complete System Documentation

**Alpha Sentinel** (also structured around the **Stock Intelligence Platform** 14-workstation architecture) is a local, institutional-style Indian equity (NSE/BSE) research workstation. It combines real-time market data, multi-period financials, technical indicators, SEBI BRSR ESG & qualitative management intelligence, and an **8-agent analytical debate engine** (powered by deterministic quant scoring and optional Google Gemini 1.5 Flash synthesis) with **governance risk gating** and **anti-hallucination numerical grounding**.

---

## 1. Objective & Core Design Principles

1. **Zero-Key Deterministic Reliability**: The entire workstation runs end-to-end without requiring an external LLM key. When `GEMINI_API_KEY` is absent or an API call fails, `llm.evaluate_stock()` seamlessly executes the deterministic quant engine in `scoring.py`.
2. **Governance Risk Gating**: High technical momentum or bullish price action cannot override severe corporate governance or promoter-pledging red flags. `judge_verdict()` explicitly caps verdicts when governance thresholds fail.
3. **Anti-Hallucination Grounding**: When Gemini generates rationale or catalyst text, `verify_grounding()` parses all numbers from the LLM output and checks whether they exist in the structured evidence bundle (within a `0.1` tolerance), attaching a `grounding_warning` if unverified figures are cited.
4. **Fast Screener via Background Cache**: Instead of querying 50 stocks on every page load, `cache.py` runs a background daemon thread (`price-cache-refresh`) that refreshes the SQLite `price_cache.db` every 15 minutes (`900s`).
5. **Full Audit Trail**: Every `GET /api/stock/<symbol>` analysis persists a snapshot of the price, verdict, confidence, agent scores, engine used, ESG score/grade, and management score to `alpha_sentinel_audit.db`.

---

## 2. End-to-End System Architecture

```mermaid
flowchart TD
    UI["Browser Terminal UI (dashboard.html)"] -->|"HTTP / JSON"| Flask["Flask Server (app.py :5050)"]

    subgraph DataLayer["1. Data & Cache Layer"]
        Flask -->|"GET /api/stock/sym"| DS["data_sources.py"]
        Flask -->|"GET /api/screener"| Cache["cache.py (price_cache.db)"]
        Flask -->|"GET /api/search"| Univ["nse_universe.py (277 NSE stocks)"]
        DS -->|"Live OHLCV, Info, Financials, News"| YF["Yahoo Finance (yfinance)"]
        Univ -->|"Fallback if <5 local hits"| YF
        Cache -->|"Background 15m batch refresh"| YF
        DS -->|"SEBI BRSR & Mgmt Dossier"| ESG["engines/esg.py"]
    end

    subgraph IntelLayer["2. Multi-Agent Intelligence Layer"]
        DS -->|"Structured Evidence Bundle"| LLM["llm.py (evaluate_stock)"]
        LLM -->|"If GEMINI_API_KEY set"| Gemini["Google Gemini 1.5 Flash API"]
        Gemini -->|"Parse JSON + verify_grounding()"| Verifier["scoring.py (verify_grounding)"]
        LLM -->|"Fallback or prefer_llm=False"| Det["scoring.py (evaluate_deterministic)"]
    end

    subgraph StorageLayer["3. Persistence & Audit Layer"]
        Verifier -->|"Final Verdict + Scores"| AuditDB["alpha_sentinel_audit.db (security_audits)"]
        Det -->|"Final Verdict + Scores"| AuditDB
    end
```

---

## 3. Request Lifecycle (`GET /api/stock/<symbol>`)

When a user searches or selects a ticker (e.g., `RELIANCE`, `TCS`, `ZOMATO`):

```mermaid
sequenceDiagram
    participant U as Dashboard UI
    participant A as app.py (Flask)
    participant D as data_sources.py
    participant E as engines/esg.py
    participant L as llm.py / scoring.py
    participant DB as alpha_sentinel_audit.db

    U->>A: GET /api/stock/RELIANCE?tf=1y
    A->>D: fetch_complete_stock_data("RELIANCE", timeframe="1y")
    D->>D: normalize_symbol("RELIANCE") -> "RELIANCE.NS"
    D->>D: Fetch yfinance info, OHLCV, income_stmt, news
    D->>D: Compute SMA20, SMA50, RSI14, RVOL, trend, valuation matrix
    D->>E: get_esg_and_management_bundle("RELIANCE")
    E-->>D: Return BRSR pillars + qualitative management scores
    D-->>A: Sanitized JSON Evidence Bundle
    A->>L: evaluate_stock(data, prefer_llm=True)
    alt GEMINI_API_KEY configured & valid
        L->>L: _call_gemini_api() -> gemini-1.5-flash
        L->>L: verify_grounding(evidence, text)
    else No key or API fallback
        L->>L: evaluate_deterministic(evidence)
    end
    L-->>A: ai_analysis (7 agent scores + judge verdict)
    A->>DB: INSERT INTO security_audits (...)
    A-->>U: Full JSON payload (data + ai_analysis)
```

---

## 4. Repository Layout: Active Runtime vs. 14-Workstation Scaffold

The repository contains **two complementary structures**:

### A. Active Production Workstation (Root Modules + `engines/esg.py`)
These files power the running server on port `5050`:
- `app.py` (311 lines) — Flask HTTP server, `.env` loader, `alpha_sentinel_audit.db` persistence, and all live REST endpoints.
- `data_sources.py` (813 lines) — Symbol normalization, `yfinance` market/financial/news ingestion, technical indicator calculations, valuation benchmarks, portfolio simulation, and autocomplete search.
- `cache.py` (478 lines) — SQLite `price_cache.db` manager, watchlist CRUD, and 15-minute background refresh daemon thread.
- `scoring.py` (480 lines) — Deterministic scoring for Scout, Technician, Fundamentalist, Newsdesk, ESG Guardian, Bull, Bear, Judge (with Governance Gating), plus `verify_grounding()`.
- `llm.py` (110 lines) — Gemini 1.5 Flash REST client (`ALPHA_SENTINEL_PROMPT`), JSON extraction, grounding verification, and deterministic fallback.
- `engines/esg.py` (582 lines) — Curated SEBI BRSR + Management registry for 7 major Indian equities plus sector-calibrated fallback synthesizers for all other symbols.
- `nse_universe.py` (373 lines) — Local search index of 277 NSE/BSE symbols (`NSE_UNIVERSE`), `DEFAULT_WATCHLIST` (20 stocks), and `DISCOVERY_POOL` (30 stocks).
- `dashboard.html` (4,454 lines) — Self-contained dark institutional terminal UI with custom HTML5 Canvas charts, SVG evidence graph, and multi-view navigation.

### B. 14-Workstation Modular Architecture (`workstations/` + Packages)
The repository also includes a modular workstation roadmap (`docs/WORKSTATION_ROADMAP.md`, `PACKAGE_MANIFEST.json`) organized into WS01–WS14:
- **Implemented / Active Modules**:
  - `config/` (`settings.py`, `scoring.py`, `symbols.py`) — Central configuration dataclass, provisional 9-pillar weights (`technical`, `fundamental`, `quantitative`, `news`, `industry`, `macro`, `risk`, `concall`, `esg`), and `normalize_symbol()`.
  - `core/` (`schemas.py`, `validators.py`, `errors.py`) — Canonical `EvidenceResult` and `ResearchRequest` dataclasses and validation helpers.
  - `api/` (`health.py`, `research.py`) — Flask Blueprints for `/api/health` and `/api/research/validate` (WS01 foundation; currently tested independently rather than mounted on `app.py`).
  - `engines/esg.py` — Fully implemented and actively imported by `data_sources.py`.
- **Scaffolded Stubs (1-line placeholders for future WS02–WS12 expansion)**:
  - `data/` (`market.py`, `fundamentals.py`, `news.py`, `macro.py`)
  - `engines/` (`technical.py`, `quantitative.py`, `fundamental.py`, `news.py`, `industry.py`, `risk.py`, `macro.py`, `concall.py`)
  - `decision/` (`scoring.py`, `confidence.py`, `final_decision.py`)
  - `intelligence/` (`specialist_agents.py`, `bull_bear.py`, `judge.py`, `gemini.py`, `verifier.py`)
  - `documents/` (`source_registry.py`, `resolver.py`, `retriever.py`, `parser.py`, `extractor.py`)
  - `research/` (`orchestrator.py`, `run_all.py`, `evidence.py`, `readiness.py`)
  - `storage/` (`database.py`, `evidence_store.py`)

---

## 5. Technical & Valuation Computation (`data_sources.py`)

### 5.1 Symbol Normalization
- `ZOMATO`, `ZOMATO.NS`, `ETERNAL` map via `TICKER_ALIASES` to `ETERNAL.NS` (display symbol returns `"ZOMATO"`).
- Index/FX/commodity symbols (`^NSEI`, `USDINR=X`, `CL=F`, `^INDIAVIX`) pass through untouched.
- Plain Indian tickers (e.g., `RELIANCE`) append `.NS` unless `.NS` or `.BO` is already present.

### 5.2 Technical Indicators (`compute_technicals_series`)
- **Moving Averages**: Rolling `SMA20` and `SMA50` (`min_periods=1`) on closing prices.
- **Trend Classification**:
  - `bullish`: `live_close > sma20_last` AND `sma20_last > sma50_last`
  - `bearish`: `live_close < sma20_last` AND `sma20_last < sma50_last`
  - `neutral`: otherwise
- **RSI (14)**: Rolling 14-period average gain vs. average loss (`compute_rsi`, defaults to `50.0` if fewer than 15 bars).
- **RVOL (Relative Volume)**: `today_vol / avg_vol_20` (where `avg_vol_20` uses `volumes.iloc[-21:-1].mean()` when `len(volumes) > 5`).
- **52-Week Position**: `(live_price - lo52) / (hi52 - lo52) * 100`.
- **Day Range Position**: `(live_close - live_low) / (live_high - live_low) * 100`.

### 5.3 Multi-Period Financials (`_build_real_financials`)
Extracts up to 4 latest fiscal periods from `yfinance` `income_stmt` (or `financials` fallback) and formats Indian Rupees in Crores (`₹... Cr`) / Lakh Crores (`₹...L Cr`):
- `Revenue`, `EBITDA`, `EBITDA Margin`, `PAT (Net Profit)`, `PAT Margin`, `EPS (Diluted)` with YoY % change between the latest two periods.

### 5.4 Sector Valuation Benchmarks (`valuation.matrix`)
Compares `P/E (TTM)`, `P/B Ratio`, `EV/EBITDA`, `EV/Sales`, `ROE (%)`, `ROCE (%)`, and `Debt / Equity` against hardcoded sector averages in `SECTOR_VAL_MAP` (covering 11 sectors: Technology, Financials, Energy, Consumer Services, Consumer Durables, FMCG, Automobile, Healthcare, Metals, Power, Industrials).
- Lower-is-better multiples: `< -15%` vs. sector = `Attractive`, `< -5%` = `Discount`, `> +20%` = `Premium`, else `Fair`.
- Higher-is-better returns (`ROE`, `ROCE`): `> +15%` = `Superior`, `> +5%` = `Above Avg`, `< -15%` = `Lagging`, else `In Line`.

---

## 6. The 8-Agent Scoring & Debate Engine (`scoring.py` & `llm.py`)

### 6.1 Deterministic Agent Formulas
All deterministic specialist scores are clamped to `[10, 95]` (except `esg_guardian`, clamped to `[10, 98]`):

| Agent | Base | Key Positive / Negative Drivers |
|---|---:|---|
| **Scout** (`score_scout`) | 50 | `+20` if `rvol >= 3.0` (`+10` if `>= 1.5`); `+15` if `pos_52w >= 85` (`-15` if `< 30`); `+10` if `day_chg > 2.0%` |
| **Technician** (`score_technician`) | 50 | `+15` if `bullish` (`-18` if `bearish`); `+12` if `55 <= rsi <= 72` (`-5` if `> 78`, `-12` if `< 35`); `+8` if `day_pos >= 75` |
| **Fundamentalist** (`score_fundamentalist`) | 50 | `+12` if `roe >= 18%`; `+8` if `capital_allocation_score >= 85` (`-10` if `< 50`); `+12` if `upside_pct >= 12%` (`-12` if `< 0`); `+8` if `buy_pct >= 75%` |
| **Newsdesk** (`score_newsdesk`) | 50 | `+min(22, (pos - neg) * 7)` if net positive headlines; `-min(25, (neg - pos) * 8)` if net negative |
| **ESG Guardian** (`score_esg_guardian`) | 50 | `+8` if `renewable_energy_pct >= 40%`; `+6` if `csr_spend_pct_net_profit >= 2.0%`; `+8` if `board_independence_pct >= 60%`; `+8` if `promoter_pledge_pct == 0` (`-16` if `> 10%`); `+10` if `mgmt_score >= 88` (`-14` if `< 60`); `-10` if `governance_red_flags` non-empty |
| **Bull** (`score_bull`) | 30 | `+18` if `rvol >= 2.5` (`+8` if `>= 1.4`); `+15` if `bullish`; `+14` if `pos_52w >= 80`; `+12` if `upside >= 10%`; `+10` if `esg_score >= 85` and `mgmt_score >= 85`; `+8` if `news_pos > news_neg` |
| **Bear** (`score_bear`) | 25 | `+20` if `bearish`; `+10` if `rvol < 0.9`; `+14` if `drawdown <= -18%`; `+12` if `pos_52w < 35`; `+12` if `upside <= 2%`; `+15` if `prom_pledge > 10%`; `+14` if `gov_score < 50`; `+8` if `red_flags`; `+12` if `news_neg > news_pos` |

### 6.2 Judge Verdict & Governance Risk Gating (`judge_verdict`)
Let `net = bull_score - bear_score` and `leadership = (pos_52w >= 60.0) or (rvol >= 2.2)`.

Governance Risk Gating triggers (`has_severe_governance_risk = True`) if **any** of:
- `gov_score < 45`
- `promoter_pledge_pct > 15.0`
- `esg_guardian_score < 40`

Decision rules:
1. **BUY**: `net >= 25` AND `leadership` AND `not has_severe_governance_risk` -> Winner `Bull`, Confidence `7–10` (`round(4 + net / 14.0)`).
2. **AVOID / Capped WATCH**: `net <= -15` OR `has_severe_governance_risk`:
   - If `has_severe_governance_risk` AND `net >= 0`: verdict is capped at **WATCH**, Winner `Bear`, Confidence `6`, rationale prefixed with `"Governance Gating Triggered: ..."`.
   - Otherwise: **AVOID**, Winner `Bear`, Confidence `6–9` (`round(4 + abs(net) / 14.0)`).
3. **WATCH**: All other cases -> Winner `Bull` if `net >= 0` else `Bear`, Confidence `4–6` (`round(4 + abs(net) / 20.0)`).

### 6.3 Gemini LLM Mode & Grounding Verifier (`llm.py`)
When `GEMINI_API_KEY` is set in `.env` or environment and `prefer_llm=True`:
- Sends `ALPHA_SENTINEL_PROMPT` + serialized evidence bundle to `https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent` with `temperature: 0.2` and `responseMimeType: "application/json"`.
- Validates that `"scores"` and `"verdict"` exist in the parsed JSON and tags `verdict["engine"] = "gemini"`.
- Calls `verify_grounding(evidence, rationale + key_catalyst)` (`scoring.py`):
  - Extracts all numeric tokens via regex `[-+]?\d*\.?\d+`.
  - Ignores common scale numbers (`0..10`, `20`, `50`, `100`).
  - Verifies every remaining number appears within `0.1` of a numeric value inside the evidence bundle; otherwise attaches `verdict["grounding_warning"]`.

---

## 7. Dashboard UI Architecture (`dashboard.html`)

- **Access Gateway & Intro**: Simulated institutional clearance gateway (`LoginGateway`) + optional canvas/video startup sequence (`Create_a_second_cinem.mp4`).
- **Command Bar & Autocomplete**: Keyboard-driven (`/` or `Ctrl+K`) ticker/command search backed by `GET /api/search`.
- **Live Ticker Strip**: Infinite scrolling marquee displaying NIFTY 50, SENSEX, BANK NIFTY, USD/INR, INDIA VIX, and CRUDE OIL via `GET /api/market/indices`.
- **8 Center Workspace Views**:
  1. `Overview` — Custom HTML5 `<canvas>` OHLC candlestick + volume + SMA20/50 + RSI14 chart with interactive crosshair, SVG Intelligence Evidence Graph, Business Profile card, and Key Metrics table.
  2. `Chart & Technicals` — Expanded technical overlay chart (`1M`, `3M`, `1Y`, `5Y`) and technical signals table.
  3. `BRSR ESG & MGMT` — SEBI BRSR Environmental, Social, Governance pillar breakdowns + Qualitative Management scores, strengths, and governance red flags.
  4. `Financials Matrix` — 4-period audited P&L statement table (Revenue, EBITDA, EBITDA Margin, PAT, PAT Margin, EPS).
  5. `Valuation Peers` — Multiples vs. Peer Average & Sector Average with status badges.
  6. `Screener` — Watchlist (up to 20) + Discovery Top Movers (up to 30) backed by `price_cache.db`.
  7. `Watchlist` — Priority watchlist table.
  8. `Portfolio Tracker` — Simulated 6-stock institutional portfolio with live cached P&L.
- **Right Intelligence Panel**: Bull vs. Bear power meter, Judge Governance & Gating verdict card, 8-agent score stack (`AGENT_ORDER`), and live clickable news feed. *(Note: `scoring.py` returns 7 keys in `scores` plus `verdict`, so the 8th `judge` bar in `AGENT_ORDER` displays a placeholder score while the full Judge synthesis renders in the Judge card directly above it.)*

---

## 8. Testing & Verification

Two test suites exist in `tests/` (configured via `pytest.ini`):
- `tests/test_foundation.py` — Tests `config.symbols.normalize_symbol` and `core.schemas.EvidenceResult`.
- `tests/test_pipeline.py` — Integration and unit tests covering symbol normalization, market indices, screener/portfolio payloads, search autocomplete (`TITAN`, `WIPRO`, `ADANI`), ESG & Management bundles, deterministic scoring, **governance risk gating** (verifying high-momentum + 28% promoter pledge cannot get `BUY`), grounding verifier, Flask endpoints, NSE universe size (`>= 250`), and watchlist SQLite CRUD.

Run tests with:
```bash
pytest
```

---

## 9. Worked Example: `RELIANCE`

1. User requests `RELIANCE` -> `normalize_symbol("RELIANCE")` resolves to `"RELIANCE.NS"`.
2. `data_sources.py` pulls live price, 52-week high/low, 1-year daily OHLCV, `income_stmt`, analyst targets, and Yahoo Finance news headlines.
3. `engines/esg.py` finds `"RELIANCE"` in `INDIAN_EQUITIES_ESG_MGMT_REGISTRY`:
   - ESG Score `82` (`Grade A`): E=`78` (`28.5%` renewable, `89.2%` water recycled), S=`84` (`2.15%` CSR = `₹1,270 Cr`), G=`85` (`0.0%` promoter pledge, `52.0%` board independence).
   - Management Score `88` (`High Quality`): Capital Allocation `90`, Promoter Integrity `88`, Concall Transparency `84`, Minority Alignment `86`, and 1 governance watchpoint (`Combined Chairman & Managing Director role`).
4. `evaluate_stock()` computes scores for Scout, Technician, Fundamentalist, Newsdesk, ESG Guardian, Bull, Bear, and Judge. Because `promoter_pledge_pct == 0.0` and `gov_score == 85`, Governance Risk Gating does not restrict the verdict.
5. `app.py` inserts the resulting record into `alpha_sentinel_audit.db` and returns the JSON payload to `dashboard.html`.

---

## 10. Known Limitations & Future Work

- **ESG/Management Coverage Beyond Top 7**: Only 7 blue chips (`RELIANCE`, `TCS`, `HDFCBANK`, `INFY`, `ITC`, `TATAMOTORS`, `BAJFINANCE`) have curated BRSR/Management dossiers in `engines/esg.py`; all other stocks use sector-calibrated baseline heuristics (`is_verified: false`).
- **Simulated Portfolio**: `GET /api/portfolio` uses 6 hardcoded share positions rather than a user-editable database portfolio.
- **Sector Benchmarks & Fallback News**: `SECTOR_VAL_MAP` and fallback news headlines in `data_sources.py` are static when `yfinance` omits fields or returns empty news.
- **Modular Expansion**: Packages `data/`, `decision/`, `documents/`, `intelligence/`, `research/`, and `storage/` are currently 1-line scaffolds awaiting WS02–WS12 implementation (official SEBI/NSE/BSE PDF ingestion, backtesting calibration, etc.).
