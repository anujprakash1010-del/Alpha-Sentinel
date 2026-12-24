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

---

# v3 · Design, intro, ownership, portfolio import, agent working (17 Dec 2026)

Research used: transcripts of "How I Create Custom AI Design Systems (That Don't Look AI-Generated)",
"How to Build Beautiful Websites with Claude (That Don't Look AI-Generated)", "How I Make Apps FEEL 10x Better",
"The Psychology Behind Boring Premium Websites", "Everything you need to know to build a Dashboard UI",
"How I Build $10K Cinematic Websites With Claude Code", plus the "avoid AI slop" guidance (no Inter/Roboto,
no purple gradients, no generic card grids, one accent with rules, restraint over decoration).

## Look & feel
- New type system: IBM Plex Sans (words), IBM Plex Mono (numbers), Instrument Serif (names, verdicts). Vendored locally (static/fonts), no Google Fonts call.
- New palette: warm graphite with hairline borders; one amber accent used only for primary actions, focus and the brand; green/red only for gains, losses and verdicts. No glows or gradients on cards.
- New logo: viewfinder corners around a candlestick ("the sentinel watching the market"). static/brand/{mark,wordmark,favicon}.svg.
- One consistent thin-line icon set (inline SVG sprite) replaces emoji/unicode symbols (☆ ✕ ↗ ⓘ ▶).
- Navigation simplified: icon rail for Research / Screener / Portfolio / History; tabs only for the six stock views (the duplicate 9-item sidebar is gone). Screener, Portfolio and History are full-width pages.
- Header cleaned up: company name in serif, sector · industry · cap as quiet text (the "SOFTWARE—APPLICATION"-style chips are gone), one Watch button, price with tick flash and count animation.
- Motion: sliding tab underline and segmented-control indicators, view cross-fades, spring drawers, skeleton shimmer, top loading line, research progress card. Reduced-motion respected.
- Overview: the eight generic tiles are replaced by a four-column "Key metrics" sheet (growth, profitability, balance sheet & cash, market view) with peer medians where Yahoo has them. Business profile is now key points + a facts list, with the full text behind "Full description".

## Intro
- Uses the project's own cinematic clip (rainy house at night → study → over the trader's shoulder → into the monitor), restored from git history to static/media/intro.mp4 unchanged.
- Captions synced to the video's own clock: "Mumbai · <current IST time>" / "While the market sleeps, the research doesn't."
- Coded hand-off: the monitor's waveform continues as a live SVG, collapses into the new logo mark, live NIFTY / SENSEX / BANK NIFTY / VIX print, then the logo flies into its exact spot in the header while the terminal fades in underneath.
- Letterbox bars, film grain and grade; sound toggle (muted by default); Skip / Esc / Enter / Space; plays once per browser session; replay from the rail; falls back to the coded reveal if the video can't play.

## Agent working (click any agent or evidence-graph node)
- Every agent now returns every rule it checked (including the ones that scored 0 and the ones skipped for missing data) with the exact thresholds (scoring.RULEBOOK).
- Drawer per agent: plain-English role, waterfall chart from the starting score through each rule to the final score, and a full rules table (input, value, result, rule, points). ←/→ moves between agents.
- Judge drawer: the decision path (gate → net ≥ 25 + leadership → net ≤ −15 → otherwise) with the branch taken, Bull vs Bear factor lists, the leadership test with live inputs, the governance gate rules marked clear/triggered, the weighted composite and how confidence was set.

## Ownership (was "Promoter holding")
- Shareholding now parsed from each quarter's SEBI XBRL filing on nsearchives.nseindia.in (8 quarters, cached for good): promoters, foreign institutions, mutual funds, insurance, other DIIs, HNIs, retail, others; shareholder count; every named holder ≥ 1%.
- Non quarter-end NSE filings (bonus/merger dates such as 29-Oct-2024) are dropped, so QoQ and YoY now compare real quarters.
- New views: 100% stacked ownership bars, zoomed promoter trend (so 50.41 → 50.49 is visible), category change table (QoQ / YoY), largest shareholders with promoter/public tags.

## Portfolio
- Import from Zerodha Console (XLSX/CSV, pledged quantities included), Kite holdings CSV, Groww holdings statement (XLSX, matched by ISIN through NSE's EQUITY_L list) or any CSV/XLSX. Preview with editable symbols, replace or merge.
- Zerodha Kite Connect Personal (free) login + one-click sync (KITE_API_KEY / KITE_API_SECRET in .env; redirect http://127.0.0.1:<port>/api/broker/kite/callback).
- Groww Trade API: paste the daily access token, sync holdings.
- Holdings are kept per source and merged per stock (weighted average cost). KPIs: value, invested, unrealised and today's P&L, top-5 weight, sectors. Allocation by stock or sector, the Sentinel verdict for every holding ("Analyse holdings" runs them all), concentration and Avoid flags.
- Tokens are stored only in the local SQLite file; nothing is sent anywhere except the broker's own API host.

## Fixes
- Dividend yield used Yahoo's trailingAnnualDividendYield, which is 0 for some payers; now prefers dividendYield.
- Launcher picks the next free port if 5050 is busy.

---

# v4 · New intro, new type, smoother (17 Dec 2026, morning)

## Intro: "noise → signal" (no footage)
The video intro is gone. The new one is built entirely in code with WebGL (three.js + bloom), about 9 seconds, skippable:
1. A crosshair and a single point ignite; HUD corners show the stage, IST clock, particle count and progress.
2. Big bang: ~22,000 particles burst into a spiral galaxy of market noise. Caption: "Every tick is noise."
3. The particles stream left to right into a 3D candlestick chart of the **real NIFTY 50** (last 90 sessions, new `/api/market/intro`), while the camera tracks along it and the live index level appears. "Until you read the signal."
4. The chart collapses into the Alpha Sentinel mark (corners, wick and amber body made of particles).
5. The camera pulls back until the particle mark is exactly lockup-sized, the particles dissolve, the crisp mark takes over and the wordmark wipes in with live NIFTY / SENSEX / BANK NIFTY / VIX.
6. A shockwave, the terminal opens as a circle from the logo, and the logo flies into its slot in the header.
Esc / Enter / Space / Skip at any time; once per browser session; replay from the rail. Offline it draws a stand-in chart; reduced-motion users skip it.

## Type
Plex Sans / Plex Mono / Instrument Serif replaced by **Geist** and **Geist Mono** (variable, vendored locally, preloaded). Hierarchy now comes from weight and tight tracking rather than a serif.

## Smoothness
- Lenis inertial scrolling on the main column, verdict panel and drawers (wheel only; trackpads and horizontal table scroll stay native).
- View Transitions cross-fade between Research / Screener / Portfolio / History.
- Price chart no longer captures the mouse wheel, so the page scrolls smoothly over it; zoom with the timeframe buttons, pinch or by dragging the price axis; kinetic drag.
- Button lift and press, agent cards nudge on hover, panel borders brighten, stable scrollbar gutters (no layout shift), tabular numbers everywhere.

## v5 (17 Dec 2026) - Sentinel Rating, Apple-style redesign, IPOs

Rating method (`methodology.py`, `forensics.py`, `macro.py`)
- Eight pillars scored 0-100: quality, growth, valuation, financial health, governance (long term);
  momentum, estimate revisions, market & sector (short term). Score = 65% long-term + 35% short-term.
- Each metric: fixed anchors per business type (standard, lender, utility, IT) averaged with the
  rank among same-sector peers when 3+ peers report it. Missing data is skipped, never guessed.
- Fair value: 2-stage earnings model, peer P/E, peer EV/EBITDA (or ROE-justified P/B for lenders),
  analyst target; uncertainty band sets the margin of safety and the "buy below" price.
- Forensics: Piotroski F-score, Altman Z'' (emerging markets), Beneish M-score.
- Market regime from NIFTY 50 trend, NSE sector-index ranking, RBI rate / rupee / crude sensitivity.
  RBI policy facts live in `macro.POLICY` - edit after each MPC meeting.
- BUY needs every test in the decision path; SELL rules are listed in the Rating tab; otherwise WATCH.

IPOs (`ipo.py`): FnOScan list + detail pages (GMP, GMP history, subscription by category,
offer-document financials). Listing view (GMP-driven) and long-term view (financials) kept separate.

UI: rebuilt (system font, light/dark following macOS, glass only on sidebar/toolbar/sheets).
The server now reloads itself when project files change (ALPHA_RELOAD=0 turns that off).
Previous version backed up in _legacy_reference/backup_v4_2026-12-17/.
