# Alpha Sentinel v2 — what was fixed and improved (17 Dec 2026)

The original files are preserved in `_legacy_reference/backup_2026-12-16/`.

## Data credibility (no more invented numbers)

| Was | Now |
|---|---|
| Analyst buy/hold/sell hard-coded 78/16/6 for every stock (+8 points to every score) | Real rating counts from Yahoo `recommendationTrend` |
| Missing analyst target → price × 1.15 (fake +15 % upside, +24 points) | Missing stays missing; rule skipped |
| Missing ROE → 18.5 %, P/E → 24.5, beta → 1.05 etc. | Missing stays missing; listed in `data_gaps` |
| No news → four invented headlines, three positive | Empty list with an honest message |
| Unknown ticker → ₹1,000 fake price and a logged WATCH verdict | HTTP 404, nothing scored or logged |
| "ROCE" was actually return on assets | ROCE = EBIT ÷ (total assets − current liabilities) from the balance sheet |
| "Peer average" = sector constant × 1.05; most Yahoo sectors fell back to Technology benchmarks | Median of up to 8 live peers (same sector, same industry first, closest market cap) |
| Dividend yield multiplied by 100 twice on new yfinance | Uses `trailingAnnualDividendYield` (fraction) × 100 |
| Cap segment: anything under ₹20,000 Cr was "Mid", never "Small" | AMFI-style cut-offs (≈ ₹1 L Cr large, ≈ ₹30,000 Cr mid) |
| ESG template for ~270 stocks: 0 % pledge, 50 % board independence, "zero waste certified" | Real Sustainalytics risk from Yahoo where published; otherwise "not available" |
| News tone used substring matching ("Enterprises" counted as "rise") | Whole-word lexicon, positive and negative words netted |
| Stale tickers: TATAMOTORS, GMRINFRA, CENTURYTEX, IDFC, TATAMTRDVR; duplicates IPCALAB, MUTHOOTFIN, JIOFIN | Renames mapped (TATAMOTORS→TMPV, GMRINFRA→GMRAIRPORT, CENTURYTEX→ABREL), TMCV added, delisted and duplicate symbols removed |

## New data

* Full **balance sheet** and **cash flow** statements, annual (4–5 years) and quarterly, plus all extra line items Yahoo provides.
* Ratios computed from statements: ROE (average equity), ROCE, EBITDA and net margin, revenue / PAT / EPS growth, 3-year revenue CAGR, debt/equity, interest coverage, current ratio, CFO/PAT, free cash flow.
* **NSE promoter holding** trend by quarter and **promoter pledge %** (live from NSE, fails soft with official links).
* Peer table with P/E, P/B, EV/EBITDA, ROE, margins, growth, D/E, dividend yield, 1-year return; add your own peers.
* Technicals: SMA 200, 1M/3M/6M/1Y returns, annualised volatility, 1-year max drawdown.
* Yahoo institutional ownership.

## Logic fixes

* **Governance gate can now trip**: it uses real pledge and promoter-trend data. If none is available it says *unverified* instead of pretending the stock is clean.
* **Gemini path no longer bypasses the gate**: the rules engine always decides; Gemini (if configured) only writes an explanation. The retired `gemini-1.5-flash` is replaced by a configurable `GEMINI_MODEL` (default `gemini-2.5-flash`). The API key is sent in a header, not the URL.
* **Grounding check rebuilt**: numbers are compared with named evidence fields (price, P/E, ROE, RSI…) instead of ~1,500 chart values, so invented figures are caught and correct ones are not flagged.
* **Scoring always uses daily bars** regardless of the chart timeframe (previously 1D charts scored 1-minute bars).
* **RVOL uses the last completed session** while the market is open (today's half-filled volume no longer reads as weak).
* **RSI is Wilder's RSI** on the server and the chart (the two used different formulas before).
* Agents skip rules with missing inputs; confidence drops one point when fewer than 60 % of inputs exist.
* Judge now has a real score (weighted composite of the five specialists) instead of a placeholder 50.
* Fundamentalist now looks at growth, leverage (not for banks/insurers), cash conversion and P/E vs peers.

## UI / UX

* New cinematic intro: night skyline → lit study window → push through the window → researcher at a live chart → dive into the monitor → terminal boot. Plays once per browser session; "▶ Intro" replays; Esc/click skips; honours reduced-motion settings.
* Professional TradingView Lightweight Charts: candles, volume, SMA 20/50, synced RSI pane, crosshair legend, zoom/scroll, 1D–MAX timeframes.
* Live price refresh every 10 s with green/red flash; market open/closed pill from the IST clock.
* Top progress bar on every request, skeleton loaders, research overlay with progress steps, toasts for errors.
* Evidence graph shows real values (inputs → agent scores → judge → verdict).
* Every "verified / audited / live / 38 ms" label that was fixed text is now bound to real state.
* Agent cards expand to show each rule and its points; untested inputs listed.
* Editable **portfolio** (stored locally) with P&L and allocation donut; editable **watchlist**; **verdict history** tab.
* News titles are HTML-escaped (headline text could previously inject markup).

## Speed

* Two-level cache (memory + SQLite `data_cache.db`) with per-data-type TTLs; restart does not refetch statements.
* All sources for a stock fetched in parallel; statements in a separate pool (no nested-pool deadlock).
* Screener: one batched download instead of 50 sequential `.info` calls; startup no longer blocks.
* gzip on JSON/HTML/JS/CSS; vendor libraries cached by the browser; audit writes off the request path.

## Live check on the Mac (17 Dec 2026, 00:38 IST)
- Ran against real Yahoo Finance + NSE data: RELIANCE, TCS, HDFCBANK, ZOMATO→ETERNAL.NS, TATAMOTORS→TMPV.NS all load with live prices, 495 daily bars, 5 annual + quarterly statements, 8 peers, 12 news items, analyst targets and NSE shareholding (RELIANCE promoter 50.44%, Sep-2026). Unknown symbols return 404.
- Cold load 1.3–2.5 s per stock; cached calls 5–40 ms.
- Fixed after the live run: dividend yield read Yahoo's `trailingAnnualDividendYield`, which is 0 for some NSE payers (RELIANCE showed 0%). It now prefers `dividendYield` (already in %), then the trailing figure, then dividendRate ÷ price.
- Launcher: if port 5050 is already in use (an older copy still running), it starts on the next free port and opens that address.
