from config.symbols import normalize_symbol
from core.schemas import EvidenceResult
import pytest

def test_special_symbols():
    assert normalize_symbol("^NSEI") == "^NSEI"
    assert normalize_symbol("USDINR=X") == "USDINR=X"
    assert normalize_symbol("CL=F") == "CL=F"
    assert normalize_symbol("GC=F") == "GC=F"

def test_indian_equity():
    assert normalize_symbol("RELIANCE") == "RELIANCE.NS"

def test_evidence_contract():
    result = EvidenceResult(symbol="RELIANCE", ticker="RELIANCE.NS", score=70, grade="WATCH", engine="technical").to_dict()
    required = {"symbol","ticker","score","grade","components","metrics","reasons","risks","data_gaps","engine","status","source_refs"}
    assert required.issubset(result)

def test_empty_symbol():
    with pytest.raises(ValueError):
        normalize_symbol("")
