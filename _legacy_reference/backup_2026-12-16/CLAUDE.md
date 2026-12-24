# CLAUDE.md — Alpha Sentinel Context Guide

This file provides immediate architectural and operational context for Claude Code (and any AI coding assistant) working in **Alpha Sentinel** (`stock_intelligence_platform`).

## 1. Read These Docs First
- **`README.md`** — Project overview, quickstart, and file layout.
- **`docs/FOUNDER_BRIEF.md`** — Problem statement, solution, key findings, and live-vs-roadmap status.
- **`docs/PROJECT_DOCUMENTATION.md`** — Full system architecture, data flow diagrams, 8-agent formulas, Governance Risk Gating, and grounding verifier logic.
- **`docs/APIS.md`** — Complete Flask REST API reference and external Yahoo Finance / Gemini API integrations.
- **`docs/DATA_SOURCES.md`** — Provenance of every metric, SQLite schemas (`price_cache.db`, `alpha_sentinel_audit.db`), and fallbacks.
- **`docs/SECURITY.md`** — Security rules (never commit `.env`, never print API keys, Gemini is not numerical authority).

## 2. Critical Architecture Distinction (Active Runtime vs. Roadmap Stubs)
- **Active Workstation Server (`python3 app.py` on `http://127.0.0.1:5050`):**
  - `app.py` — Flask server, REST API routes, `.env` loader, and SQLite audit logging (`alpha_sentinel_audit.db`).
  - `data_sources.py` — `yfinance` market/OHLCV/financial/news ingestion, technicals (`SMA20`, `SMA50`, `RSI14`, `RVOL`), sector valuation benchmarks, portfolio simulation, and symbol search.
  - `cache.py` — 15-minute background daemon thread refreshing `price_cache.db` (20 watchlist + 30 discovery stocks) and watchlist CRUD.
  - `scoring.py` — Deterministic scoring for Scout, Technician, Fundamentalist, Newsdesk, ESG Guardian, Bull, Bear, and Judge (with Governance Risk Gating) + `verify_grounding()`.
  - `llm.py` — Optional Google Gemini (`gemini-1.5-flash`) debate client with automatic fallback to `scoring.evaluate_deterministic()`.
  - `engines/esg.py` — Curated SEBI BRSR ESG & Qualitative Management profiles for 7 flagship equities (`RELIANCE`, `TCS`, `HDFCBANK`, `INFY`, `ITC`, `TATAMOTORS`, `BAJFINANCE`) plus sector-calibrated fallback models for all other tickers.
  - `nse_universe.py` — 277-stock local NSE/BSE universe index, `DEFAULT_WATCHLIST`, and `DISCOVERY_POOL`.
  - `dashboard.html` — Self-contained dark terminal frontend (custom HTML5 Canvas charts, SVG evidence graph, 8 center views, right AI debate panel).
- **Modular 14-Workstation Scaffold (`WS01`–`WS14` in `workstations/`):**
  - `config/`, `core/`, `api/` (`api/health.py`, `api/research.py`) are implemented WS01 foundation modules (not currently mounted onto `app.py`).
  - `data/`, `decision/`, `documents/`, `intelligence/`, `research/`, `storage/`, and `engines/` (except `engines/esg.py`) are 1-line placeholder stubs reserved for future modular migration.

## 3. Core Rules & Invariants
1. **Never bypass Governance Risk Gating**: In `scoring.judge_verdict()`, if `gov_score < 45`, `promoter_pledge_pct > 15.0`, or `esg_guardian_score < 40`, `BUY` must be blocked (capped to `WATCH` or `AVOID`).
2. **Gemini is never sole numerical authority**: All LLM outputs go through `verify_grounding(evidence, text)` (`scoring.py`), and the platform must always work with zero API keys via deterministic mode.
3. **Never commit secrets or runtime DBs**: `.env`, `*.db`, `*.db-shm`, `*.db-wal`, and `*.sqlite` are gitignored.

## 4. Common Commands
- Start server: `python3 app.py` (listens on `http://127.0.0.1:5050`)
- Run tests: `pytest` (covers `tests/test_foundation.py` and `tests/test_pipeline.py`)
