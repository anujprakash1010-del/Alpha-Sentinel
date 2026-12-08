# Alpha Sentinel — Multi-Agent Indian Equity & SEBI BRSR Intelligence Platform

**Alpha Sentinel** is a local, institutional-style quant & fundamental research workstation for Indian equities (**NSE / BSE**). It combines real-time market data, multi-period financials, technical indicators, **SEBI BRSR ESG & Qualitative Management intelligence**, and an **8-agent debate engine** (deterministic quant + optional Google Gemini 1.5 Flash) with **Governance Risk Gating** and **anti-hallucination numerical grounding**.

---

## Documentation Index

| Guide | Purpose |
|---|---|
| **[Founder Brief (`docs/FOUNDER_BRIEF.md`)](docs/FOUNDER_BRIEF.md)** | Executive overview to pitch/explain the problem, solution, findings, and 2-minute demo to a founder. |
| **[System Documentation (`docs/PROJECT_DOCUMENTATION.md`)](docs/PROJECT_DOCUMENTATION.md)** | Deep dive into how the whole system works: architecture diagrams, scoring formulas, gating logic, UI, and worked example. |
| **[API Reference (`docs/APIS.md`)](docs/APIS.md)** | Full specification of all Flask REST endpoints, payloads, WS01 blueprints, and external Yahoo Finance / Gemini APIs. |
| **[Data Sources & Storage (`docs/DATA_SOURCES.md`)](docs/DATA_SOURCES.md)** | Where every metric comes from (`yfinance`, 277-stock NSE index, BRSR registry, SQLite caches/audits, and fallbacks). |
| **[Workstation Roadmap (`docs/WORKSTATION_ROADMAP.md`)](docs/WORKSTATION_ROADMAP.md)** | 14-workstation modular roadmap (`WS01`–`WS14`). |
| **[Security Rules (`docs/SECURITY.md`)](docs/SECURITY.md)** | Secret handling, source validation, and LLM numerical authority rules. |

---

## Key Capabilities

- **8-Agent Institutional Debate Panel**: **Scout**, **Technician**, **Fundamentalist**, **Newsdesk**, **ESG Guardian**, **Bull**, **Bear**, and **Judge** score every stock across momentum, trend, valuation, news tone, and governance.
- **Governance Risk Gating**: Compromised governance (Governance Score `< 45`, Promoter Pledge `> 15%`, or ESG Guardian `< 40`) automatically blocks `BUY` verdicts and caps conviction to `WATCH` or `AVOID`.
- **Zero-Key Deterministic Mode + Optional Gemini 1.5 Flash**: Works offline/without API keys via `scoring.py`; when `GEMINI_API_KEY` is set in `.env`, uses `gemini-1.5-flash` with `verify_grounding()` to flag any unverified figures.
- **15-Minute Auto-Refreshing Screener (`price_cache.db`)**: Background daemon tracks 20 watchlist + 30 discovery stocks using `yf.download()` and `fast_info`.
- **277+ NSE/BSE Equity Search**: Instant local autocomplete (`nse_universe.py`) with live `yf.Search()` fallback for any unlisted ticker.
- **Full Audit Persistence (`alpha_sentinel_audit.db`)**: Every `/api/stock/<symbol>` call logs timestamped prices, verdicts, confidence, Bull/Bear scores, ESG scores, and management scores to SQLite.
- **Bloomberg-Inspired Terminal UI (`dashboard.html`)**: Custom HTML5 Canvas OHLC + SMA20/50 + RSI14 charts, SVG Evidence Graph, BRSR ESG & Management dossier, Financials Matrix, Peer Valuation, Screener, Watchlist, and Portfolio Tracker.

---

## Quickstart

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```
*(Requires Python 3.11+ with `flask`, `requests`, `yfinance`, `google-generativeai`, and `pandas` via `yfinance`.)*

### 2. Configure Environment (Optional)
Copy `.env.example` to `.env`:
```bash
cp .env.example .env
```
Add `GEMINI_API_KEY` to enable Gemini LLM debate (optional; without it, Alpha Sentinel runs in 100% deterministic mode):
```env
GEMINI_API_KEY=your_gemini_api_key_here
PORT=5050
```

### 3. Run the Workstation
```bash
python3 app.py
```
Open **[http://127.0.0.1:5050](http://127.0.0.1:5050)** in your browser.

### 4. Run Tests
```bash
pytest
```

---

## Project Structure

```text
stock_intelligence_platform/
├── app.py                  # Flask server, REST routes, SQLite audit persistence (:5050)
├── data_sources.py         # yfinance market/financial/news ingestion, technicals, valuation, search
├── cache.py                # 15-min background SQLite price cache (price_cache.db) & watchlist CRUD
├── scoring.py              # 8-agent deterministic scoring, Governance Gating, verify_grounding()
├── llm.py                  # Optional Gemini 1.5 Flash debate client + deterministic fallback
├── nse_universe.py         # 277-stock NSE/BSE local index, default watchlist & discovery pool
├── dashboard.html          # Single-page terminal frontend (Canvas charts, SVG evidence graph, 8 views)
├── engines/esg.py          # SEBI BRSR ESG & Qualitative Management engine (7 curated + sector model)
├── api/, config/, core/    # WS01 Foundation schemas, settings, validators & health/validate blueprints
├── data/, decision/,       # WS02–WS12 modular workstation stubs for future expansion
│   documents/, intelligence/,
│   research/, storage/
├── demo_data/              # 8 static reference stock JSON snapshots
├── docs/                   # Comprehensive documentation (Founder Brief, Architecture, APIs, Data Sources)
└── tests/                  # Pytest unit & integration tests (test_foundation.py, test_pipeline.py)
```
