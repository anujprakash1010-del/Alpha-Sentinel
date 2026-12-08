# Alpha Sentinel — Founder Brief & Executive Overview

*A clear, non-jargon guide to explaining **Alpha Sentinel** to a founder: the problem we are solving, how the platform works, what insights we uncover, and where the product stands today.*

---

## 1. The One-Line Pitch

**Alpha Sentinel** is a local, institutional-grade AI equity research workstation for Indian stocks (NSE/BSE) that turns fragmented market prices, financials, news, and corporate governance disclosures into an auditable **BUY / WATCH / AVOID** decision backed by an 8-agent debate and hard governance guardrails.

---

## 2. The Problem We Are Solving

Retail investors, analysts, and small funds in India face four chronic problems when researching NSE/BSE equities:

1. **Fragmented Data Silos**: Price charts live on TradingView/brokers, financials on Screener/annual reports, news across business portals, and governance/BRSR sustainability disclosures buried inside 200-page PDFs. Stitching this together takes hours per stock.
2. **Momentum Blindness & Value Traps**: Standard stock screeners and technical tools celebrate breakouts and high relative volume without checking corporate governance. In India, high-momentum stocks with **elevated promoter share pledging** or weak governance routinely suffer sudden drawdowns.
3. **LLM Hallucination in Financial AI**: Generic AI chatbots sound confident while inventing P/E ratios, price targets, or earnings figures—making them unusable for real capital allocation.
4. **Black-Box Scores**: Most platforms give a single opaque rating without showing *why* bull vs. bear arguments conflict or keeping an audit log of past calls.

---

## 3. What Alpha Sentinel Does (Our Solution)

Alpha Sentinel unifies market data, quantitative scoring, corporate governance checks, and multi-agent debate into one terminal-style workstation (`http://127.0.0.1:5050`):

### Step 1: Assemble a Grounded Evidence Bundle
For any NSE/BSE ticker (across 277 pre-indexed Indian stocks plus live search fallback for any listed symbol), the system builds one structured evidence bundle combining:
- Live price, 52-week range, intraday position, and OHLCV candlesticks (`1D` to `5Y`)
- Technical signals: `SMA20`, `SMA50`, `RSI(14)`, `RVOL` (relative volume), and trend alignment
- 4-year audited Income Statement metrics (`Revenue`, `EBITDA`, `PAT`, `EPS` in ₹ Crores) and relative valuation multiples (`P/E`, `P/B`, `EV/EBITDA`, `ROE`, `ROCE`, `Debt/Equity`) vs. sector benchmarks
- Live headline sentiment from Yahoo Finance news feeds
- **SEBI BRSR ESG Pillars** (Environmental, Social, Governance) and **Qualitative Management Score** (Capital Allocation, Promoter Integrity, Concall Transparency, Minority Alignment)

### Step 2: Run an 8-Agent Structured Debate
Instead of one monolithic score, Alpha Sentinel runs 8 specialized analytical perspectives:
1. **Scout** — Screens universe leadership, 52W positioning, and volume surges (`RVOL`)
2. **Technician** — Evaluates trend alignment (`SMA20`/`SMA50`), `RSI(14)`, and intraday closing strength
3. **Fundamentalist** — Scores `ROE`, capital allocation discipline, and analyst target upside
4. **Newsdesk** — Quantifies net positive vs. negative headline catalysts
5. **ESG Guardian** — Audits SEBI BRSR metrics, board independence, CSR compliance, and promoter share pledging
6. **Bull** — Builds the strongest conviction case to buy (including an ESG + Management quality multiplier)
7. **Bear** — Builds the downside case (drawdowns, stretched valuation, negative news, governance flags)
8. **Judge** — Weighs `Bull - Bear` spread, leadership confirmation, and governance risk to output `BUY` / `WATCH` / `AVOID` + `1–10` confidence + catalyst

### Step 3: Enforce Two Safety Guardrails
- **Governance Risk Gating**: Even if a stock has a strong `Bull` score (`net >= +25`) and breakout momentum, if Governance Score `< 45`, Promoter Pledge `> 15%`, or ESG Guardian `< 40`, the Judge **blocks `BUY`** and caps the verdict to `WATCH` or `AVOID`.
- **Anti-Hallucination Grounding Verifier**: If Gemini 1.5 Flash is enabled (`GEMINI_API_KEY`), every number cited in the AI verdict rationale/catalyst is automatically checked against the raw evidence bundle; any unverified number triggers a `grounding_warning`.
- **100% Deterministic Fallback**: If no API key is configured or the LLM call fails, the deterministic quant engine produces repeatable, zero-hallucination scores and verdicts locally.

### Step 4: Persist an Audit Trail
Every stock evaluation is automatically logged to SQLite (`alpha_sentinel_audit.db`) with timestamp, price, verdict, confidence, Bull/Bear spread, engine (`gemini` or `deterministic`), ESG score/grade, and management score.

---

## 4. What We Are Finding (Key Outputs & Insights)

When you run a stock through Alpha Sentinel, here is what the platform surfaces:

1. **Where Price Momentum Agrees—or Clashes—with Fundamentals**: A stock can look bullish on charts (`Technician: 77/100`) while trading at a valuation premium (`Valuation Matrix: Premium`) or facing negative news drag (`Newsdesk`). Splitting agents exposes these tensions immediately.
2. **Governance Red Flags Early**: Promoter share pledging, combined Chairman/MD roles, or weak board independence are surfaced right next to price action and directly gate the final recommendation.
3. **Quality Compounding Multiplier**: Blue-chip compounders with clean zero-pledge governance, high ROE, and high BRSR compliance (e.g., `TCS` at ESG `AAA` / Mgmt `95`, `INFY` at `AAA` / `92`, `HDFCBANK` at `AA` / `91`) earn structural conviction bonuses in the Bull case.
4. **Fast Market Discovery**: A 15-minute auto-refreshing SQLite screener (`price_cache.db`) tracks 50 top NSE stocks (20 watchlist + 30 discovery movers) so users immediately spot the biggest daily movers without waiting on slow live scans.

---

## 5. Honest Current Status: What Is Production-Live vs. Roadmap

When speaking to a founder, clarity on what is **working today** versus what is **next on the roadmap** builds high credibility:

### Working Live Today
- Full Flask workstation (`http://127.0.0.1:5050`) with Bloomberg-inspired dark terminal UI (`Overview`, `Chart & Technicals`, `BRSR ESG & MGMT`, `Financials Matrix`, `Valuation Peers`, `Screener`, `Watchlist`, `Portfolio Tracker`)
- Live NSE/BSE market data, 4-year financials, news, and search across 277+ stocks via `yfinance`
- 15-minute SQLite background price cache (`price_cache.db`) and persistent verdict audit DB (`alpha_sentinel_audit.db`, 231+ recorded audits)
- Complete 8-agent deterministic scoring engine + optional Gemini 1.5 Flash debate + numerical grounding verifier + Governance Risk Gating
- Automated unit & integration tests (`tests/test_foundation.py`, `tests/test_pipeline.py`)

### Current Limitations / Next Milestones (WS02–WS14 Roadmap)
1. **BRSR Registry Expansion**: Rich curated BRSR + Management dossiers currently cover **7 flagship NIFTY companies** (`RELIANCE`, `TCS`, `HDFCBANK`, `INFY`, `ITC`, `TATAMOTORS`, `BAJFINANCE`); other stocks use sector-calibrated baselines (`is_verified: false`). Next step (`WS09 Document Intelligence`): automated parsing of official NSE/BSE BRSR PDFs and earnings concall transcripts.
2. **Real Portfolio & Backtesting**: Portfolio Tracker currently uses a 6-stock simulated institutional portfolio; `WS12 Backtesting + Calibration` is planned to empirically calibrate agent weights against historical audit snapshots in `alpha_sentinel_audit.db`.
3. **Modular Refactor Completion**: `workstations/` defines a 14-workstation modular target (`data/`, `decision/`, `documents/`, `intelligence/`, `research/`, `storage/`) whose stub files are ready to absorb the working root logic for scale-out deployment.

---

## 6. 2-Minute Demo Script for a Founder

1. **Open `http://127.0.0.1:5050`**, enter the terminal, and point out the live NSE ticker strip (`NIFTY 50`, `SENSEX`, `BANK NIFTY`, `USD/INR`, `INDIA VIX`).
2. **Search `RELIANCE` or `TCS`** via `/` (`Ctrl+K`) -> show live candlestick + SMA20/SMA50 + RSI14 chart, the **Intelligence Evidence Graph**, and the **8-Agent Debate Panel** on the right.
3. **Click the `BRSR ESG & MGMT` tab** -> explain how Environmental/Social/Governance metrics and Management Capital Allocation sit alongside technicals—and how **Governance Risk Gating** blocks `BUY` calls on risky promoters.
4. **Open `Screener`** -> highlight instant load from the 15-minute background SQLite cache (`Watchlist` + `Discovery Top Movers`).
5. **Summarize the edge**: *"Bloomberg-grade terminal UX + multi-agent debate + Indian SEBI BRSR governance gating + zero-hallucination numerical grounding, running locally with or without an LLM key."*
