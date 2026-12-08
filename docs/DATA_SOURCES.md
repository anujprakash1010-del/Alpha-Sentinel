# Alpha Sentinel — Data Sources, Caching & Persistence

This document maps **every piece of data** in Alpha Sentinel to its exact origin—distinguishing between **live market feeds**, **local curated registries**, **SQLite persistence**, and **heuristic/fallback baselines**.

---

## 1. Data Provenance Matrix

| Data Domain | Primary Source | Secondary / Fallback Source | Freshness / Cadence | Implemented In |
|---|---|---|---|---|
| **Live Stock Price, Volume, 52W Range** | Yahoo Finance (`yfinance` `Ticker.info` / `Ticker.history`) | Fallback price (`1000.0` / `995.0`) if offline & no history | Real-time on request | `data_sources.py` |
| **OHLCV Price History & Technicals** | Yahoo Finance (`Ticker.history` -> `SMA20`, `SMA50`, `RSI14`, `RVOL`) | 1-month daily history fallback (`period="1mo"`) | On request / timeframe click | `data_sources.py` |
| **Financial Matrix (Revenue, EBITDA, PAT, EPS)** | Yahoo Finance (`Ticker.income_stmt` / `Ticker.financials`) | Empty list `[]` (UI shows "Data unavailable") | On request (up to 4 FYs) | `data_sources.py` |
| **Valuation Ratios & Analyst Consensus** | Yahoo Finance (`trailingPE`, `priceToBook`, `enterpriseToEbitda`, `targetMeanPrice`, etc.) | Default baselines (e.g., `PE 24.5`, `buy_pct 78%`, `num_analysts 35`) + static `SECTOR_VAL_MAP` | On request | `data_sources.py` |
| **Live News & Headline Sentiment** | Yahoo Finance (`Ticker.news`, up to 10 items) + keyword tone scorer | 4 static synthetic headlines if `tk.news` is empty/offline | On request | `data_sources.py` |
| **Market Indices Ticker Strip** | Yahoo Finance (`^NSEI`, `^BSESN`, `^NSEBANK`, `USDINR=X`, `^INDIAVIX`, `CL=F`) | Static baseline index values if offline | On request / polling | `data_sources.py` |
| **Screener (Watchlist + Discovery)** | SQLite `price_cache.db` populated via `yf.download()` + `fast_info` | Keeps previous cached row values via `COALESCE` | Every **15 minutes** (`900s`) | `cache.py` |
| **Ticker Autocomplete Universe** | Local curated list of **277 NSE/BSE equities** (`NSE_UNIVERSE`) | Live `yf.Search(q, max_results=8)` if `<5` local hits | Instant local / live fallback | `nse_universe.py`, `data_sources.py` |
| **SEBI BRSR ESG & Qualitative Management** | Curated in-code registry (`INDIAN_EQUITIES_ESG_MGMT_REGISTRY`) for **7 blue chips** | Sector-calibrated ESG synthesizer + heuristic management profile (`is_verified: false`) | Static / on request | `engines/esg.py` |
| **Multi-Agent Debate & Verdict** | Google Gemini (`gemini-1.5-flash`) if `GEMINI_API_KEY` set | Deterministic quant scoring (`scoring.evaluate_deterministic`) | On request | `llm.py`, `scoring.py` |
| **Portfolio Tracker** | 6 hardcoded institutional positions priced via `price_cache.db` | `buy_price * 1.1` if symbol not in cache | Cached live prices | `data_sources.py` |
| **Demo Fixtures** | Local JSON snapshots (`demo_data/*.json`, 8 tickers) & `universe.json` (34 tickers) | — | Static reference files | `demo_data/`, `universe.json` |

---

## 2. Live Market Data Ingestion (`yfinance` via `data_sources.py`)

### 2.1 NSE/BSE Symbol Resolution (`normalize_symbol`)
- Appends `.NS` by default for NSE equities (e.g., `RELIANCE` -> `RELIANCE.NS`).
- Preserves explicit `.NS` / `.BO` suffixes and Yahoo special symbols (`^NSEI`, `USDINR=X`, `CL=F`, `^INDIAVIX`).
- Maps ticker renames via `TICKER_ALIASES`: `ZOMATO` / `ZOMATO.NS` / `ETERNAL` -> `ETERNAL.NS` (while `clean_display_symbol` displays `"ZOMATO"`).

### 2.2 Financial Statements (`_build_real_financials`)
Pulls up to 4 annual columns from `tk.income_stmt` (falling back to `tk.financials`), extracting:
- `Total Revenue` / `Operating Revenue` / `Revenue`
- `EBITDA` / `Normalized EBITDA` / `Operating Income`
- `Net Income` / `Net Income Common Stockholders`
- `Diluted EPS` / `Basic EPS`
Values are formatted into Indian Crores (`₹... Cr`) and Lakh Crores (`₹...L Cr`), and YoY % change is computed across the two latest columns.

### 2.3 News Sentiment Scoring (`fetch_complete_stock_data`)
Parses up to 10 headlines from `tk.news` (handling both `yfinance` v1 flat dicts and v2 nested `content` objects) and classifies each headline:
- **Positive**: matches `rise`, `surge`, `gain`, `profit`, `beat`, `growth`, `buy`, `record`, `upgrade`, `outperform`, `bull`, `high`, `rally`.
- **Negative**: matches `fall`, `drop`, `loss`, `decline`, `cut`, `risk`, `pressure`, `downgrade`, `probe`, `fraud`, `miss`, `bear`, `down`.
- **Neutral**: all other headlines.

---

## 3. Curated SEBI BRSR ESG & Management Registry (`engines/esg.py`)

Alpha Sentinel distinguishes between **verified curated profiles** (`is_verified: true`) and **sector-calibrated baselines** (`is_verified: false`):

1. **Curated Profiles (`is_verified: true`) — 7 Companies**:
   - `RELIANCE` (ESG `82` / `A`, Mgmt `88`)
   - `TCS` (ESG `92` / `AAA`, Mgmt `95`)
   - `HDFCBANK` (ESG `87` / `AA`, Mgmt `91`)
   - `INFY` (ESG `91` / `AAA`, Mgmt `92`)
   - `ITC` (ESG `89` / `AA`, Mgmt `89`)
   - `TATAMOTORS` (ESG `84` / `A`, Mgmt `87`)
   - `BAJFINANCE` (ESG `83` / `A`, Mgmt `93`)
   Each entry stores Environmental (`scope_1_2_ghg_intensity`, `renewable_energy_pct`, `water_recycled_pct`, `zero_waste_landfill_certified`, `epr_compliance_pct`), Social (`gender_diversity_pct`, `median_remuneration_ratio`, `csr_spend_pct_net_profit`, `csr_amount_cr`, `ltifr_safety_rate`), Governance (`board_independence_pct`, `chairman_md_split`, `promoter_pledge_pct`, `auditor_quality`, `rpt_scrutiny_status`), and Qualitative Management (`capital_allocation_score`, `promoter_integrity_score`, `concall_transparency_score`, `minority_shareholder_alignment_score`, `key_strengths`, `governance_red_flags`).

2. **Dynamic Sector Model (`is_verified: false`) — All Other Stocks**:
   - `ESGEngine` assigns calibrated E/S/G pillar baselines by sector (`tech/software/it`, `finance/bank/nbfc`, `energy/oil/metal/mining`, or general default) weighted as `0.30*E + 0.30*S + 0.40*G`.
   - `ManagementEngine` computes a baseline score (`78`) weighted as `0.35*Capital + 0.30*Promoter + 0.20*Concall + 0.15*Minority`.

---

## 4. SQLite Databases & Local Storage

Three SQLite database files live in the project root:

### 4.1 `price_cache.db` (Managed by `cache.py`, WAL mode)
- **`price_cache` table** (currently holds 50 tracked stocks: 20 `DEFAULT_WATCHLIST` + 30 `DISCOVERY_POOL`):
  - Columns: `symbol`, `name`, `sector`, `cap`, `price`, `prev_close`, `change_pct`, `volume`, `market_cap`, `pe`, `pb`, `day_high`, `day_low`, `hi_52w`, `lo_52w`, `updated_at`.
  - Refreshed immediately on server startup and every `900` seconds by daemon thread `price-cache-refresh` using `yf.download(..., period="5d")` + `yf.Ticker().fast_info` (and `.info` fallback for P/E and P/B).
- **`watchlist` table** (currently holds 20 symbols):
  - Columns: `symbol`, `added_at`.
  - Seeded from `nse_universe.DEFAULT_WATCHLIST` if empty; mutated via `GET/POST/DELETE /api/watchlist`.

### 4.2 `alpha_sentinel_audit.db` (Managed by `app.py`)
- **`security_audits` table** (currently holds 231 historical audit rows):
  - Columns: `id`, `timestamp` (IST), `symbol`, `name`, `price`, `day_change_pct`, `verdict`, `confidence`, `winner`, `rationale`, `key_catalyst`, `bull_score`, `bear_score`, `net`, `engine`, `esg_score`, `esg_grade`, `mgmt_score`.
  - Written on every `GET /api/stock/<symbol>` request for full decision auditability.

### 4.3 `stock_audit.db`
- Legacy/auxiliary SQLite database containing `runs` and `verdicts` tables from earlier pipeline runs (not actively written by `app.py`).

---

## 5. Planned Document Intelligence Layer (`documents/`)

In the 14-workstation roadmap (`WS09_Document_Intelligence`), `documents/` (`source_registry.py`, `resolver.py`, `retriever.py`, `parser.py`, `extractor.py`) is scaffolded to ingest official primary documents (NSE/BSE filings, annual reports, BRSR PDFs, concall transcripts) so that future ESG and fundamental facts are parsed directly from statutory sources rather than curated dictionaries.
