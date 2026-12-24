"""NSE shareholding XBRL: 2025+ fractions, 2025 percent values and the 2022 taxonomy."""
import nse_data

P = '<in-bse-shp:ShareholdingAsAPercentageOfTotalNumberOfShares contextRef="{c}" unitRef="pure" decimals="INF">{v}</in-bse-shp:ShareholdingAsAPercentageOfTotalNumberOfShares>'
N = '<in-bse-shp:NameOfTheShareholder contextRef="{c}">{n}</in-bse-shp:NameOfTheShareholder>'


def _doc(fmt, scale):
    ctx = (lambda b: f"{b}_ContextI") if fmt == "new" else (lambda b: f"{b}I")
    vals = {"ShareholdingOfPromoterAndPromoterGroup": 50.44, "InstitutionsForeign": 16.67,
            "MutualFundsOr" + ("UTI" if fmt == "new" else "Uti"): 10.31, "InsuranceCompanies": 9.47,
            "InstitutionsDomestic": 21.72, "PublicShareholding": 49.56, "ShareholdingPattern": 100,
            "ResidentIndividualShareholdersHoldingNominalShareCapitalUpToRsTwoLakh": 7.24,
            "ResidentIndividualShareholdersHoldingNominalShareCapitalInExcessOfRsTwoLakh": 1.43}
    body = "".join(P.format(c=ctx(k), v=v * scale) for k, v in vals.items())
    if fmt == "new":
        body += N.format(c="D_InsuranceCompanies_Context15", n="Life Insurance Corporation of India")
        body += P.format(c="InsuranceCompanies_Context15", v=7.11 * scale)
        body += N.format(c="D_OthersIndianShareholders_Context15", n="Promoter Holdco LLP")
        body += P.format(c="OthersIndianShareholders_Context15", v=11.11 * scale)
    else:
        body += N.format(c="DetailsOfSharesHeldByInsuranceCompanies001D", n="Life Insurance Corporation of India")
        body += P.format(c="DetailsOfSharesHeldByInsuranceCompanies001I", v=7.11 * scale)
        body += N.format(c="DetailsOfSharesHeldByOthersIndianShareholders001D", n="Promoter Holdco LLP")
        body += P.format(c="DetailsOfSharesHeldByOthersIndianShareholders001I", v=11.11 * scale)
    return f"<xbrli:xbrl>{body}</xbrli:xbrl>"


def test_all_formats_agree():
    for fmt, scale in (("new", 0.01), ("new", 1), ("old", 1)):
        r = nse_data.parse_shp_xbrl(_doc(fmt, scale))
        b = r["breakdown"]
        assert b["promoter"] == 50.44 and b["fii"] == 16.67 and b["mf"] == 10.31, (fmt, scale, b)
        assert b["other_dii"] == 1.94 and b["retail"] == 7.24
        assert abs(sum(b[k] for k in ("promoter", "fii", "dii", "retail", "hni", "others")) - 100) < 0.05
        top = {h["name"]: h for h in r["top_holders"]}
        assert top["Life Insurance Corporation of India"]["group"] == "public"
        assert top["Promoter Holdco LLP"]["group"] == "promoter" and top["Promoter Holdco LLP"]["pct"] == 11.11


def test_quarter_rows_drop_adhoc_filings():
    rows = nse_data._quarter_rows([{"date": "30-SEP-2026"}, {"date": "29-OCT-2024"}, {"date": "30-JUN-2026"}, {"date": "30-JUN-2026"}])
    assert [r["quarter"] for r in rows] == ["Sep 26", "Jun 26"]
