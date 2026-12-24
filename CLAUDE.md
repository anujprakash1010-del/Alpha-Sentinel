# CLAUDE.md — Alpha Sentinel context guide

Read `README.md` first, then `docs/UPGRADE_NOTES.md` (v2 changes). Older docs in `docs/` describe v1.

## Runtime (python3 app.py → http://127.0.0.1:5050)
- `market_data.py` — the ONLY module that calls yfinance. Cache via `cached(key, kind, fn, persist)`; TTLs in `TTL`.
- `nse_data.py` — NSE public JSON for promoter holding / pledge. Must fail soft.
- `data_sources.py` — builds the evidence bundle. Never invent values: missing = None + `data_gaps`.
- `scoring.py` — agents use `Agent.rule(label, value, fn)`; a None value skips the rule. Judge + governance gate.
- `llm.py` — Gemini writes a narrative only. The rules engine always decides.
- `cache.py` — screener / watchlist / portfolio in `price_cache.db`.
- Frontend: `dashboard.html`, `static/js/app.js`, `static/js/intro.js`, `static/css/*.css`, vendor libs in `static/vendor/`.

## Invariants
1. No fabricated data or fallback numbers anywhere in the pipeline.
2. Governance gate blocks BUY (pledge > 15 %, promoter holding −5 pts/yr, governance pillar < 45, ESG Guardian < 40).
3. Scoring uses daily bars and completed-session RVOL, independent of the chart timeframe.
4. Never commit `.env` or `*.db`. Never push to a remote unless the user asks.

## Commands
- Run: `python3 app.py` · Tests (offline, fake yfinance): `python3 -m pytest -q`
- Live tests against Yahoo: `ALPHA_LIVE_TESTS=1 python3 -m pytest -q`
