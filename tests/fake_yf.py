"""Offline stand-in for the parts of yfinance Alpha Sentinel uses.

Used ONLY by the test-suite so tests run without network access. Shapes
match yfinance 1.x (DataFrames with the same column / index names).
Numbers are synthetic and deterministic per symbol.
"""
from __future__ import annotations

import hashlib
import math
import random
from types import SimpleNamespace

import pandas as pd

__version__ = "fake-1.0"
UNKNOWN = {"NOSUCH.NS", "ZZZZ.NS", "REL.NS"}


def _rng(sym):
    return random.Random(int(hashlib.md5(sym.encode()).hexdigest()[:8], 16))


def _bars(sym, n, freq="B"):
    r = _rng(sym)
    p = 200 + r.random() * 3000
    idx = pd.bdate_range(end=pd.Timestamp("2026-12-16"), periods=n, freq=freq, tz="Asia/Kolkata")
    rows = []
    drift = (r.random() - 0.45) * 0.002
    for _ in idx:
        o = p
        p = max(5, p * math.exp(drift + r.gauss(0, 0.016)))
        h, l = max(o, p) * (1 + r.random() * 0.01), min(o, p) * (1 - r.random() * 0.01)
        rows.append((o, h, l, p, int(1e6 + r.random() * 4e6)))
    return pd.DataFrame(rows, index=idx, columns=["Open", "High", "Low", "Close", "Volume"])


SECTORS = {"RELIANCE": ("Energy", "Oil & Gas Refining & Marketing"), "TCS": ("Technology", "Information Technology Services"),
           "INFY": ("Technology", "Information Technology Services"), "HDFCBANK": ("Financial Services", "Banks - Regional")}


class _FastInfo:
    def __init__(self, t):
        self._t = t

    def __getattr__(self, k):
        h = self._t.history(period="5d")
        m = {"last_price": h["Close"].iloc[-1], "previous_close": h["Close"].iloc[-2], "open": h["Open"].iloc[-1],
             "day_high": h["High"].iloc[-1], "day_low": h["Low"].iloc[-1], "last_volume": h["Volume"].iloc[-1],
             "year_high": h["High"].max() * 1.1, "year_low": h["Low"].min() * 0.9,
             "market_cap": 1.5e12, "currency": "INR"}
        if k in m:
            return m[k]
        raise AttributeError(k)


class Ticker:
    def __init__(self, sym):
        self.ticker = sym
        self._r = _rng(sym)

    def _known(self):
        return self.ticker not in UNKNOWN

    @property
    def info(self):
        if not self._known():
            return {"trailingPegRatio": None}
        base = self.ticker.split(".")[0]
        sec, ind = SECTORS.get(base, ("Industrials", "Specialty Industrial Machinery"))
        r = self._r
        price = float(_bars(self.ticker, 260)["Close"].iloc[-1])
        return {
            "longName": f"{base.title()} Limited", "shortName": f"{base} LTD", "sector": sec, "industry": ind,
            "currentPrice": price, "regularMarketPrice": price, "previousClose": price * 0.99,
            "marketCap": 1e11 + r.random() * 1.5e13, "trailingPE": 10 + r.random() * 40, "forwardPE": 15 + r.random() * 20,
            "priceToBook": 1 + r.random() * 8, "enterpriseToEbitda": 6 + r.random() * 20, "enterpriseToRevenue": 1 + r.random() * 5,
            "returnOnEquity": 0.05 + r.random() * 0.25, "operatingMargins": 0.08 + r.random() * 0.25,
            "profitMargins": 0.05 + r.random() * 0.2, "revenueGrowth": -0.05 + r.random() * 0.3,
            "earningsGrowth": -0.1 + r.random() * 0.4, "debtToEquity": r.random() * 120,
            "trailingAnnualDividendYield": r.random() * 0.03, "beta": 0.6 + r.random(), "52WeekChange": -0.2 + r.random() * 0.6,
            "recommendationKey": "buy", "numberOfAnalystOpinions": 30, "targetMeanPrice": price * (0.95 + r.random() * 0.3),
            "longBusinessSummary": f"{base.title()} Limited operates across several businesses in India.",
            "fullTimeEmployees": 50000, "city": "Mumbai", "country": "India", "website": "https://example.com",
            "financialCurrency": "INR", "bookValue": price / 4,
        }

    @property
    def fast_info(self):
        if not self._known():
            raise KeyError("no data")
        return _FastInfo(self)

    def history(self, period="1y", interval="1d", **kw):
        if not self._known():
            return pd.DataFrame()
        n = {"1d": 75, "5d": 125, "1mo": 22, "3mo": 64, "6mo": 126, "1y": 250, "2y": 500, "5y": 260, "max": 240}.get(period, 250)
        if interval in ("5m", "15m"):
            idx = pd.date_range(end=pd.Timestamp("2026-12-16 15:25", tz="Asia/Kolkata"), periods=n, freq="5min")
            b = _bars(self.ticker + interval, n)
            b.index = idx
            return b
        return _bars(self.ticker, n).iloc[-n:]

    def _stmt(self, rows, cols):
        r = self._r
        dates = [pd.Timestamp(f"{2026 - i}-03-31") for i in range(cols)]
        data = {}
        for name, base in rows.items():
            data[name] = [base * (1 - 0.1 * i) * (0.9 + r.random() * 0.2) for i in range(cols)]
        return pd.DataFrame(data, index=dates).T

    def get_income_stmt(self, freq="yearly", **kw):
        if not self._known():
            return pd.DataFrame()
        return self._stmt({"TotalRevenue": 9e12, "EBITDA": 1.6e12, "EBIT": 1.1e12, "InterestExpense": 2.4e11,
                           "PretaxIncome": 9e11, "TaxProvision": 2.2e11, "NetIncomeCommonStockholders": 7e11,
                           "DilutedEPS": 51.0, "GrossProfit": 3e12, "DilutedAverageShares": 1.35e10},
                          4 if freq == "yearly" else 6)

    def get_balance_sheet(self, freq="yearly", **kw):
        if not self._known():
            return pd.DataFrame()
        return self._stmt({"TotalAssets": 1.8e13, "CurrentAssets": 6e12, "CurrentLiabilities": 5e12,
                           "TotalDebt": 3.5e12, "StockholdersEquity": 8e12, "CashAndCashEquivalents": 1.2e12,
                           "NetDebt": 2.3e12, "TotalLiabilitiesNetMinorityInterest": 1e13, "Inventory": 1.5e12},
                          4 if freq == "yearly" else 5)

    def get_cash_flow(self, freq="yearly", **kw):
        if not self._known():
            return pd.DataFrame()
        return self._stmt({"OperatingCashFlow": 1.3e12, "CapitalExpenditure": -1.1e12, "FreeCashFlow": 2e11,
                           "InvestingCashFlow": -1.2e12, "FinancingCashFlow": -1e11, "CashDividendsPaid": -6e10},
                          4 if freq == "yearly" else 4)

    def get_news(self, count=10, **kw):
        if not self._known():
            return []
        heads = ["{s} shares rise after strong quarterly profit", "{s} faces probe over disclosure lapse",
                 "Brokerages upgrade {s} on margin expansion", "{s} announces board meeting date",
                 "{s} stock falls as costs weigh on outlook", "Enterprises index steady; {s} flat"]
        base = self.ticker.split(".")[0]
        return [{"id": str(i), "content": {"title": h.format(s=base), "pubDate": f"2026-12-1{5 - i % 5}T0{i}:30:00Z",
                 "provider": {"displayName": "Reuters"}, "canonicalUrl": {"url": f"https://example.com/{i}"},
                 "summary": "Summary text."}} for i, h in enumerate(heads[:count])]

    @property
    def news(self):
        return self.get_news()

    @property
    def recommendations_summary(self):
        if not self._known():
            return pd.DataFrame()
        return pd.DataFrame([{"period": "0m", "strongBuy": 8, "buy": 14, "hold": 6, "sell": 2, "strongSell": 1}])

    @property
    def analyst_price_targets(self):
        p = float(_bars(self.ticker, 260)["Close"].iloc[-1])
        return {"current": p, "low": p * 0.8, "high": p * 1.4, "mean": p * 1.14, "median": p * 1.12}

    @property
    def major_holders(self):
        return pd.DataFrame({"Value": [0.5, 0.28, 0.56, 1200]},
                            index=["insidersPercentHeld", "institutionsPercentHeld", "institutionsFloatPercentHeld", "institutionsCount"])

    @property
    def institutional_holders(self):
        return pd.DataFrame([{"Holder": "LIC of India", "pctHeld": 0.06}])

    @property
    def sustainability(self):
        if self.ticker.startswith("TCS"):
            return pd.DataFrame({"esgScores": {"totalEsg": 14.2, "environmentScore": 1.1, "socialScore": 8.0,
                                               "governanceScore": 5.1, "highestControversy": 2, "percentile": 12.0,
                                               "peerGroup": "Software & Services", "ratingYear": 2026, "ratingMonth": 9}})
        raise Exception("No fundamentals data found")


def download(symbols, period="5d", interval="1d", group_by="ticker", **kw):
    syms = symbols if isinstance(symbols, list) else [symbols]
    frames = {s: Ticker(s).history(period=period) for s in syms if s not in UNKNOWN}
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, axis=1)


class Search:
    def __init__(self, q, max_results=8):
        self.quotes = [{"symbol": f"{q.upper()}.NS", "quoteType": "EQUITY", "longname": f"{q.title()} Ltd", "sectorDisp": "Industrials"}]


config = SimpleNamespace()
