"""Holdings import: Zerodha Console XLSX, Kite CSV, Groww XLSX and a generic CSV."""
import io

import openpyxl
import pytest

import brokers


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    monkeypatch.setattr(brokers, "isin_master", lambda: {"INE002A01018": {"symbol": "RELIANCE", "name": "Reliance Industries Limited"},
                                                          "INE467B01029": {"symbol": "TCS", "name": "Tata Consultancy Services Limited"}})
    monkeypatch.setattr(brokers.md, "search", lambda q, max_results=8: [])


def _xlsx(rows):
    wb = openpyxl.Workbook()
    ws = wb.active
    for r in rows:
        ws.append(r)
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


def test_zerodha_console_xlsx():
    data = _xlsx([["Client ID", "AB1234"], [], ["Equity Holdings Statement as on 2026-12-16"], [],
                  ["Symbol", "ISIN", "Sector", "Quantity Available", "Quantity Discrepant", "Quantity Long Term",
                   "Quantity Pledged (Margin)", "Quantity Pledged (Loan)", "Average Price", "Previous Closing Price",
                   "Unrealized P&L", "Unrealized P&L Pct."],
                  ["RELIANCE", "INE002A01018", "ENERGY", 8, 0, 8, 2, 0, 1150.5, 1240, 900, 7.8],
                  ["TCS", "INE467B01029", "IT", 3, 0, 3, 0, 0, 3200, 2562, -1914, -19.9]])
    p = brokers.parse_holdings_file("holdings-AB1234.xlsx", data)
    assert p["broker"] == "zerodha"
    rel = next(r for r in p["rows"] if r["symbol"] == "RELIANCE")
    assert rel["shares"] == 10 and rel["avg_cost"] == 1150.5   # available + pledged
    assert {r["symbol"] for r in p["rows"]} == {"RELIANCE", "TCS"}


def test_kite_csv():
    csv = 'Instrument,Qty.,Avg. cost,LTP,Invested,Cur. val,P&L,Net chg.,Day chg.\n"INFY",5,1500.25,1600,7501.25,8000,498.75,6.65,0.5\n"IDEA-BE",100,9.1,8,910,800,-110,-12,-1\n'
    p = brokers.parse_holdings_file("holdings.csv", csv.encode())
    assert [r["symbol"] for r in p["rows"]] == ["INFY", "IDEA"]
    assert p["rows"][0]["avg_cost"] == 1500.25


def test_groww_xlsx_by_isin_and_name():
    data = _xlsx([["Name", "Shruti"], ["Holdings statement as on 16-12-2026"], [],
                  ["Stock Name", "ISIN", "Quantity", "Average buy price", "Buy value", "Closing price", "Closing value", "Unrealised P&L"],
                  ["RELIANCE INDUSTRIES LTD", "INE002A01018", 4, 1300, 5200, 1240, 4960, -240],
                  ["HDFC BANK LTD", "", 2, "1,700.00", 3400, 879, 1758, -1642],
                  ["Total", None, None, None, 8600, None, 6718, -1882]])
    p = brokers.parse_holdings_file("Holdings_Statement.xlsx", data)
    assert p["broker"] == "groww"
    syms = {r["symbol"]: r for r in p["rows"]}
    assert "RELIANCE" in syms and syms["RELIANCE"]["match"].startswith("ISIN")
    assert syms["HDFCBANK"]["avg_cost"] == 1700.0
    assert len(p["rows"]) == 2  # total row skipped


def test_bad_file():
    with pytest.raises(ValueError):
        brokers.parse_holdings_file("x.csv", b"a,b,c\n1,2,3\n")


def test_import_and_portfolio_merge(client):
    import cache
    cache.clear_portfolio()
    cache.import_holdings([{"symbol": "RELIANCE", "shares": 10, "avg_cost": 1000}], "zerodha")
    cache.import_holdings([{"symbol": "RELIANCE", "shares": 5, "avg_cost": 1300}, {"symbol": "TCS", "shares": 2, "avg_cost": None}], "groww")
    p = cache.get_portfolio()
    rel = next(x for x in p["positions"] if x["symbol"] == "RELIANCE")
    assert rel["shares"] == 15 and rel["avg_cost"] == 1100.0 and rel["sources"] == ["groww", "zerodha"]
    assert "TCS" in p["cost_unknown"]
    # replace semantics: a fresh Zerodha sync drops old Zerodha rows only
    cache.import_holdings([{"symbol": "INFY", "shares": 1, "avg_cost": 1500}], "zerodha")
    syms = {x["symbol"] for x in cache.get_portfolio()["positions"]}
    assert syms == {"RELIANCE", "TCS", "INFY"}
    r = client.get("/api/portfolio").get_json()
    assert "brokers" in r and "verdict_mix" in r
    cache.clear_portfolio()
