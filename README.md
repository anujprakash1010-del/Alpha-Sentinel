# Alpha Sentinel — Indian Equity Research Terminal (v2)

A local research workstation for NSE / BSE stocks. Type any listed company and get, on one screen:
live price and chart, full **income statement, balance sheet and cash flow** (annual and quarterly),
ratios, **live peer comparison**, news, analyst consensus, **NSE promoter holding and pledge data**,
ESG risk, and a transparent **BUY / WATCH / AVOID** verdict from an 8-agent rules engine with a
governance gate. Opens with a cinematic intro.

Runs entirely on your machine. No paid APIs. No API key required.

## Run it

```bash
cd ~/Downloads/stock_intelligence_platform
python3 -m pip install -U -r requirements.txt   # once; keeps yfinance current
python3 app.py
```

Open **http://127.0.0.1:5050**. The first stock takes 2–5 s (live fetch); repeat views are instant (cached).

Optional AI note: put `GEMINI_API_KEY=...` in `.env`. Gemini then writes a short explanation of the
verdict; it never changes the verdict, and every number it writes is checked against the data.

## Where the data comes from

| Data | Source | Refresh |
|---|---|---|
| Live price, day range, volume | Yahoo Finance (`yfinance` fast quote) | every 10 s in the UI (8 s server cache) |
| Chart candles (1D … MAX) | Yahoo Finance history | 60 s intraday / 15 min daily |
| Income, balance sheet, cash flow — annual & quarterly | Yahoo Finance fundamentals (company filings) | 6 h cache |
| Valuation multiples, ROE, margins | Yahoo Finance | 10 min |
| Peer comparison | Live Yahoo data for same-sector peers (median) | 6 h |
| Analyst targets and rating counts | Yahoo Finance (`analyst_price_targets`, `recommendations_summary`) | 1 h |
| News | Yahoo Finance news feed | 10 min |
| Promoter holding, promoter pledge | NSE India public JSON (`corporate-share-holdings-master`, `corporate-pledgedata`) | 6 h |
| ESG risk | Sustainalytics via Yahoo Finance (where published) | 6 h |
| BRSR profile / management notes | Hand-curated for 6 large caps (clearly labelled) | static |
| Screener (watchlist + 30 movers) | One batched Yahoo download | 2 min (market open) / 5 min |

If a source has no value, the app shows "—" and lists it under data gaps. **Nothing is invented.**
The scoring engine skips any rule whose input is missing and lowers confidence when coverage is low.

## How the verdict is made

1. Seven agents score the evidence: Scout (momentum/volume), Technician (trend, RSI, 200-DMA),
   Fundamentalist (ROE, ROCE, growth, leverage, cash conversion, P/E vs peers, analyst upside),
   Newsdesk (headline tone), ESG Guardian (ESG risk, pledge, promoter trend, management), Bull, Bear.
2. Every agent shows its working: click an agent in the right panel to see each rule and its points.
3. Judge: `net = Bull − Bear`.
   **BUY** if net ≥ 25 and the stock shows leadership (top 40 % of 52-week range or RVOL ≥ 2)
   and the governance gate passes. **AVOID** if net ≤ −15. Otherwise **WATCH**.
4. Governance gate (blocks BUY): promoter pledge > 15 %, promoter holding down > 5 pts in a year,
   curated governance pillar < 45, or ESG Guardian < 40. If no governance data exists, the gate
   reports **unverified** and a BUY loses one confidence point.
5. Every full analysis is logged to `alpha_sentinel_audit.db` (Verdict history tab).

## Files

```
app.py            Flask server + REST API + audit log
market_data.py    Yahoo access: 2-level cache (memory + data_cache.db), parallel fetch, symbol renames
nse_data.py       NSE shareholding / pledge (best effort, fails soft)
data_sources.py   Evidence bundle: technicals, statements, ratios, peers, news tone
scoring.py        8 agents, judge, governance gate, grounding check
llm.py            Optional Gemini narrative (explains, never decides)
cache.py          Screener refresh, watchlist, portfolio (price_cache.db)
engines/esg.py    ESG (Yahoo Sustainalytics + curated profiles)
dashboard.html    App shell; static/js/app.js (UI), static/js/intro.js (cinematic intro)
static/vendor/    GSAP, TradingView Lightweight Charts (bundled, work offline)
tests/            pytest suite, runs offline with a yfinance test double
```

## Tests

```bash
python3 -m pytest -q
```

## Keyboard

`/` or `⌘K` search · `1`–`9` switch views · `r` refresh the stock · `Esc` close / skip intro

Not investment advice. Yahoo Finance and NSE data are unofficial feeds and can be delayed or incomplete.


## Portfolio import (v3)
Portfolio → Import or sync:
- Upload the holdings file from Zerodha Console / Kite or Groww (XLSX or CSV).
- Or connect Zerodha with a free Kite Connect *Personal* app: add `KITE_API_KEY` and `KITE_API_SECRET` to `.env`,
  set the redirect URL to `http://127.0.0.1:5050/api/broker/kite/callback`, restart, then "Log in with Kite".
- Or paste a Groww Trade API access token (needs Groww's API plan; tokens expire at 6 AM).
Everything stays in the local `price_cache.db`.
