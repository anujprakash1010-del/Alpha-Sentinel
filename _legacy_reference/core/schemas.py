"""Canonical data contracts for the Stock Intelligence Platform.

Phase 1 deliberately contains contracts only. Business calculations are added in
later phases and must return these shapes.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class EvidenceResult:
    symbol: str
    ticker: str
    score: Optional[float]
    grade: Optional[str]
    components: Dict[str, Any] = field(default_factory=dict)
    metrics: Dict[str, Any] = field(default_factory=dict)
    reasons: List[str] = field(default_factory=list)
    risks: List[str] = field(default_factory=list)
    data_gaps: List[str] = field(default_factory=list)
    engine: str = ""
    status: str = "ready"
    source_refs: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ResearchRequest:
    symbol: str


@dataclass
class HealthResult:
    status: str
    service: str
    version: str
