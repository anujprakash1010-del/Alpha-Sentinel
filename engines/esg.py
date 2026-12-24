"""Alpha Sentinel - ESG and management-quality data.

Two honest sources, clearly labelled:

1. Yahoo Finance ESG risk scores (Sustainalytics), fetched live where Yahoo
   publishes them. Lower risk score = better. Converted to a 0-100 "quality"
   score as 100 - 2 x risk (capped) so it sits on the same scale as the rest.
2. A small hand-curated profile for a few large caps (manually entered from
   annual reports / BRSR; values are not linked to a specific filing and
   should be checked against the latest BRSR before relying on them).

Every other stock gets ``available: False`` - no invented template values.
Official BRSR filings: see the NSE link in the governance block.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

INDIAN_EQUITIES_ESG_MGMT_REGISTRY: Dict[str, Dict[str, Any]] = {
    "RELIANCE": {
        "esg_score": 82,
        "esg_grade": "A",
        "mgmt_score": 88,
        "mgmt_grade": "High Quality",
        "pillars": {
            "environmental": {
                "score": 78,
                "scope_1_2_ghg_intensity": "412 tCO2e/₹Cr",
                "renewable_energy_pct": 28.5,
                "water_recycled_pct": 89.2,
                "zero_waste_landfill_certified": True,
                "epr_compliance_pct": 100.0,
                "summary": "Aggressive $10B clean energy transition with massive solar giga-factories; high refinery baseline offset by green hydrogen roadmap."
            },
            "social": {
                "score": 84,
                "gender_diversity_pct": 19.8,
                "median_remuneration_ratio": "1:245",
                "csr_spend_pct_net_profit": 2.15,
                "csr_amount_cr": 1270.0,
                "ltifr_safety_rate": 0.12,
                "summary": "Largest corporate CSR contributor in India via Reliance Foundation (₹1,270+ Cr); strong health & safety protocols."
            },
            "governance": {
                "score": 85,
                "board_independence_pct": 52.0,
                "chairman_md_split": False,
                "promoter_pledge_pct": 0.0,
                "auditor_quality": "Big 4 (Deloitte / SRBC)",
                "rpt_scrutiny_status": "Clean Audit Review",
                "summary": "Zero promoter pledge, tier-1 global institutional board representation (Aramco, Google, KKR nominees)."
            }
        },
        "management_qualitative": {
            "capital_allocation_score": 90,
            "capital_allocation_verdict": "Exemplary",
            "capital_allocation_thesis": "Pioneered world-class digital telecom (Jio) and organized retail (Reliance Retail) cash engines, successfully pivoting from cyclical hydrocarbons.",
            "promoter_integrity_score": 88,
            "promoter_integrity_verdict": "Institutional Pillar",
            "promoter_integrity_thesis": "Long track record of wealth creation; zero default or debt stress; successfully deleveraged via $35B global equity raises.",
            "concall_transparency_score": 84,
            "concall_transparency_verdict": "Clear & Detailed",
            "concall_transparency_thesis": "Comprehensive quarterly presentations with deep segmental guidance; strategic Q&A addressed by top executive leadership.",
            "minority_shareholder_alignment_score": 86,
            "minority_shareholder_alignment_verdict": "Strong",
            "minority_shareholder_alignment_thesis": "Consistent bonus issues, rights offerings, and value unlocking via retail/telecom subsidiary demarcations.",
            "key_strengths": [
                "Zero promoter share pledge with massive net-cash balance sheet agility",
                "Track record of creating India's dominant telecom and retail market leaders",
                "Commitment to Net Zero Carbon by 2035 with ₹75,000 Cr green capex"
            ],
            "governance_red_flags": [
                "Combined Chairman & Managing Director role (SEBI LODR voluntary split pending)"
            ]
        }
    },
    "TCS": {
        "esg_score": 92,
        "esg_grade": "AAA",
        "mgmt_score": 95,
        "mgmt_grade": "Gold Standard",
        "pillars": {
            "environmental": {
                "score": 90,
                "scope_1_2_ghg_intensity": "14.2 tCO2e/₹Cr",
                "renewable_energy_pct": 61.4,
                "water_recycled_pct": 94.0,
                "zero_waste_landfill_certified": True,
                "epr_compliance_pct": 100.0,
                "summary": "Leader in Scope 1/2 decarbonization; 61% renewable energy consumption across global delivery centers."
            },
            "social": {
                "score": 93,
                "gender_diversity_pct": 35.8,
                "median_remuneration_ratio": "1:180",
                "csr_spend_pct_net_profit": 2.22,
                "csr_amount_cr": 820.0,
                "ltifr_safety_rate": 0.02,
                "summary": "Industry-leading 35.8% female workforce diversity with comprehensive STEM upskilling programs."
            },
            "governance": {
                "score": 94,
                "board_independence_pct": 60.0,
                "chairman_md_split": True,
                "promoter_pledge_pct": 0.0,
                "auditor_quality": "Big 4 (BSR & Co / KPMG)",
                "rpt_scrutiny_status": "Flawless",
                "summary": "Tata Group ethics framework (TCOC); independent board majority and zero promoter pledging."
            }
        },
        "management_qualitative": {
            "capital_allocation_score": 96,
            "capital_allocation_verdict": "World Class",
            "capital_allocation_thesis": "Unrivaled capital return policy; payouts >85% of Free Cash Flow via dividends and buybacks with industry-leading ROE (>48%).",
            "promoter_integrity_score": 98,
            "promoter_integrity_verdict": "Highest Tata Trust",
            "promoter_integrity_thesis": "Tata Trust backing with impeccable ethics record; zero regulatory or forensic infractions.",
            "concall_transparency_score": 92,
            "concall_transparency_verdict": "High Candor",
            "concall_transparency_thesis": "Clear commentary on TCV deal wins, margin levers, hiring trends, and regional IT demand dynamics.",
            "minority_shareholder_alignment_score": 95,
            "minority_shareholder_alignment_verdict": "Flawless",
            "minority_shareholder_alignment_thesis": "Shareholder-friendly capital returns with consistent high cash dividends and predictable buyback execution.",
            "key_strengths": [
                "Highest Tata governance standard with zero promoter pledge",
                "Superior capital allocation: ROE > 48% with near 90% FCF distribution",
                "Industry benchmark in ESG decarbonization and gender diversity"
            ],
            "governance_red_flags": []
        }
    },
    "HDFCBANK": {
        "esg_score": 87,
        "esg_grade": "AA",
        "mgmt_score": 91,
        "mgmt_grade": "High Quality",
        "pillars": {
            "environmental": {
                "score": 82,
                "scope_1_2_ghg_intensity": "8.5 tCO2e/₹Cr",
                "renewable_energy_pct": 34.0,
                "water_recycled_pct": 65.0,
                "zero_waste_landfill_certified": True,
                "epr_compliance_pct": 100.0,
                "summary": "Rapid green branch rollout with target to achieve carbon neutrality across operations by FY32."
            },
            "social": {
                "score": 88,
                "gender_diversity_pct": 24.2,
                "median_remuneration_ratio": "1:155",
                "csr_spend_pct_net_profit": 2.08,
                "csr_amount_cr": 950.0,
                "ltifr_safety_rate": 0.04,
                "summary": "Parivartan CSR initiative impacting 10M+ rural lives; robust financial inclusion and PSL lending track record."
            },
            "governance": {
                "score": 92,
                "board_independence_pct": 66.7,
                "chairman_md_split": True,
                "promoter_pledge_pct": 0.0,
                "auditor_quality": "Big 4 (Price Waterhouse)",
                "rpt_scrutiny_status": "Strict RBI Compliance",
                "summary": "Institutional professionally-managed bank with no individual promoter family control; 67% independent board."
            }
        },
        "management_qualitative": {
            "capital_allocation_score": 92,
            "capital_allocation_verdict": "Prudent & Consistent",
            "capital_allocation_thesis": "Conservative underwriting navigating multiple credit cycles; industry-low Gross NPA (<1.3%) and solid NIM discipline.",
            "promoter_integrity_score": 94,
            "promoter_integrity_verdict": "Institutional Gold",
            "promoter_integrity_thesis": "Widely held institutional structure; pristine compliance track record with RBI and global regulators.",
            "concall_transparency_score": 88,
            "concall_transparency_verdict": "Detailed & Analytical",
            "concall_transparency_thesis": "Thorough disclosure of LCR, deposit accretion rates, merger integration milestones, and credit cost trajectories.",
            "minority_shareholder_alignment_score": 90,
            "minority_shareholder_alignment_verdict": "High",
            "minority_shareholder_alignment_thesis": "Compounding book value per share at ~18% CAGR over two decades with steady dividend distributions.",
            "key_strengths": [
                "Professionally managed with high board independence and zero promoter risk",
                "Conservative underwriting culture maintaining pristine asset quality through cycles",
                "Smooth execution of mega-merger with HDFC Ltd"
            ],
            "governance_red_flags": []
        }
    },
    "INFY": {
        "esg_score": 91,
        "esg_grade": "AAA",
        "mgmt_score": 92,
        "mgmt_grade": "Gold Standard",
        "pillars": {
            "environmental": {
                "score": 93,
                "scope_1_2_ghg_intensity": "9.8 tCO2e/₹Cr",
                "renewable_energy_pct": 68.2,
                "water_recycled_pct": 100.0,
                "zero_waste_landfill_certified": True,
                "epr_compliance_pct": 100.0,
                "summary": "Carbon Neutral since 2020 (30 years ahead of Paris Accord); 100% water self-sustainable campuses."
            },
            "social": {
                "score": 90,
                "gender_diversity_pct": 39.5,
                "median_remuneration_ratio": "1:195",
                "csr_spend_pct_net_profit": 2.10,
                "csr_amount_cr": 440.0,
                "ltifr_safety_rate": 0.01,
                "summary": "Top-tier 39.5% female representation; world-class Infosys Leadership Institute & Mysore training hub."
            },
            "governance": {
                "score": 91,
                "board_independence_pct": 75.0,
                "chairman_md_split": True,
                "promoter_pledge_pct": 0.0,
                "auditor_quality": "Big 4 (Deloitte)",
                "rpt_scrutiny_status": "Clean",
                "summary": "Pioneered Indian corporate governance under Narayana Murthy; 75% independent board."
            }
        },
        "management_qualitative": {
            "capital_allocation_score": 90,
            "capital_allocation_verdict": "Disciplined",
            "capital_allocation_thesis": "Policy to return 85% of cumulative FCF over 5-year periods; robust ROE (>30%) with organic digital capabilities.",
            "promoter_integrity_score": 94,
            "promoter_integrity_verdict": "Exemplary",
            "promoter_integrity_thesis": "Benchmark for corporate transparency and shareholder democracy in India.",
            "concall_transparency_score": 91,
            "concall_transparency_verdict": "High Transparency",
            "concall_transparency_thesis": "Detailed guidance ranges for revenue and operating margins; explicit disclosures on large deal TCV.",
            "minority_shareholder_alignment_score": 92,
            "minority_shareholder_alignment_verdict": "Strong",
            "minority_shareholder_alignment_thesis": "Regular capital returns through buybacks and progressive dividend increases.",
            "key_strengths": [
                "Carbon neutral leader with 68% renewable energy footprint",
                "Industry-high female workforce participation at 39.5%",
                "Independent board majority (75%) with clear Chairman/CEO separation"
            ],
            "governance_red_flags": []
        }
    },
    "ITC": {
        "esg_score": 89,
        "esg_grade": "AA",
        "mgmt_score": 89,
        "mgmt_grade": "High Quality",
        "pillars": {
            "environmental": {
                "score": 94,
                "scope_1_2_ghg_intensity": "32.0 tCO2e/₹Cr",
                "renewable_energy_pct": 45.0,
                "water_recycled_pct": 100.0,
                "zero_waste_landfill_certified": True,
                "epr_compliance_pct": 100.0,
                "summary": "Carbon Positive for 18 years, Water Positive for 21 years, Solid Waste Recycling Positive for 16 years."
            },
            "social": {
                "score": 91,
                "gender_diversity_pct": 18.5,
                "median_remuneration_ratio": "1:210",
                "csr_spend_pct_net_profit": 2.30,
                "csr_amount_cr": 480.0,
                "ltifr_safety_rate": 0.08,
                "summary": "e-Choupal network empowers 4M+ Indian farmers; afforestation program greening over 1M acres."
            },
            "governance": {
                "score": 82,
                "board_independence_pct": 50.0,
                "chairman_md_split": False,
                "promoter_pledge_pct": 0.0,
                "auditor_quality": "Big 4 (SRBC & Co / EY)",
                "rpt_scrutiny_status": "Clean",
                "summary": "Widely held conglomerate with BAT (British American Tobacco) and Indian domestic institutions as anchor holders; zero debt."
            }
        },
        "management_qualitative": {
            "capital_allocation_score": 87,
            "capital_allocation_verdict": "Value-Unlocking Focus",
            "capital_allocation_thesis": "Historic drag from capital-intensive hotels resolved via asset-right hotel demerger; FMCG business scaling profitability.",
            "promoter_integrity_score": 92,
            "promoter_integrity_verdict": "Institutional Grade",
            "promoter_integrity_thesis": "Professionally managed board with zero single-promoter dominance; strong risk-mitigation culture.",
            "concall_transparency_score": 86,
            "concall_transparency_verdict": "Constructive",
            "concall_transparency_thesis": "Institutional investor days with deep granularity across Agri, Paperboards, Cigarettes, and FMCG segments.",
            "minority_shareholder_alignment_score": 90,
            "minority_shareholder_alignment_verdict": "High",
            "minority_shareholder_alignment_thesis": "Dividend payout ratio maintained at 80–85% of PAT, delivering defensive high dividend yields (>3.2%).",
            "key_strengths": [
                "World's only enterprise of its size that is Carbon, Water, and Solid Waste Recycling Positive",
                "High dividend yield backed by massive free cash generation",
                "Strategic hotel business demerger enhancing capital return profile"
            ],
            "governance_red_flags": [
                "Combined Chairman and Managing Director position (Sanjiv Puri)"
            ]
        }
    },
    "TATAMOTORS": {
        "esg_score": 84,
        "esg_grade": "A",
        "mgmt_score": 87,
        "mgmt_grade": "High Quality",
        "pillars": {
            "environmental": {
                "score": 86,
                "scope_1_2_ghg_intensity": "74.0 tCO2e/₹Cr",
                "renewable_energy_pct": 38.4,
                "water_recycled_pct": 82.0,
                "zero_waste_landfill_certified": True,
                "epr_compliance_pct": 100.0,
                "summary": "India's EV market pioneer (>70% passenger EV share); JLR Reimagine roadmap targeting net zero by 2039."
            },
            "social": {
                "score": 83,
                "gender_diversity_pct": 15.2,
                "median_remuneration_ratio": "1:175",
                "csr_spend_pct_net_profit": 2.05,
                "csr_amount_cr": 115.0,
                "ltifr_safety_rate": 0.18,
                "summary": "Tata Group employee safety framework with massive skill transformation for electric drivetrain manufacturing."
            },
            "governance": {
                "score": 84,
                "board_independence_pct": 55.6,
                "chairman_md_split": True,
                "promoter_pledge_pct": 0.0,
                "auditor_quality": "Big 4 (BSR & Co)",
                "rpt_scrutiny_status": "Clean",
                "summary": "Tata Sons backed with zero promoter pledge; transparent segmental reporting across JLR, PV, CV, and EV."
            }
        },
        "management_qualitative": {
            "capital_allocation_score": 89,
            "capital_allocation_verdict": "Turnaround Masterclass",
            "capital_allocation_thesis": "Spectacular deleveraging execution; net auto debt reduced near zero; demerger into Commercial and Passenger entities unlocking value.",
            "promoter_integrity_score": 95,
            "promoter_integrity_verdict": "Tata Group Excellence",
            "promoter_integrity_thesis": "Full institutional backing of Tata Sons; pristine reputation and zero governance compromises.",
            "concall_transparency_score": 88,
            "concall_transparency_verdict": "Extremely Candid",
            "concall_transparency_thesis": "Separate detailed quarterly concalls for JLR and India business with granular order book and margin bridge analysis.",
            "minority_shareholder_alignment_score": 85,
            "minority_shareholder_alignment_verdict": "High",
            "minority_shareholder_alignment_thesis": "Resumed dividend distributions post turnaround; DVR share conversion created clean single-equity capital structure.",
            "key_strengths": [
                "Dominant 70%+ market leadership in Indian Electric Passenger Vehicles",
                "Aggressive balance sheet debt reduction to net cash",
                "Value-accretive corporate demerger structuring"
            ],
            "governance_red_flags": []
        }
    },
    "BAJFINANCE": {
        "esg_score": 83,
        "esg_grade": "A",
        "mgmt_score": 93,
        "mgmt_grade": "Gold Standard",
        "pillars": {
            "environmental": {
                "score": 76,
                "scope_1_2_ghg_intensity": "7.2 tCO2e/₹Cr",
                "renewable_energy_pct": 25.0,
                "water_recycled_pct": 58.0,
                "zero_waste_landfill_certified": False,
                "epr_compliance_pct": 100.0,
                "summary": "Financial services footprint with low direct operational emissions; digital app ecosystem reducing branch paperwork."
            },
            "social": {
                "score": 85,
                "gender_diversity_pct": 17.8,
                "median_remuneration_ratio": "1:160",
                "csr_spend_pct_net_profit": 2.12,
                "csr_amount_cr": 260.0,
                "ltifr_safety_rate": 0.02,
                "summary": "Extensive rural lending network promoting financial inclusion with strict fair practice lending code."
            },
            "governance": {
                "score": 88,
                "board_independence_pct": 58.3,
                "chairman_md_split": True,
                "promoter_pledge_pct": 0.0,
                "auditor_quality": "Big 4 (Deloitte / Price Waterhouse)",
                "rpt_scrutiny_status": "Clean",
                "summary": "Bajaj Group pedigree; strong independent board oversight with Sanjiv Bajaj and Rajeev Jain leading risk governance."
            }
        },
        "management_qualitative": {
            "capital_allocation_score": 96,
            "capital_allocation_verdict": "Industry Benchmark",
            "capital_allocation_thesis": "Phenomenal execution led by Rajeev Jain; compounding AUM at >28% CAGR while maintaining industry-high ROA (>4.5%) and ROE (>22%).",
            "promoter_integrity_score": 94,
            "promoter_integrity_verdict": "Highest Bajaj Pedigree",
            "promoter_integrity_thesis": "Bajaj promoter group known for ethical governance, prudent leverage, and shareholder trust.",
            "concall_transparency_score": 94,
            "concall_transparency_verdict": "Masterclass in Candor",
            "concall_transparency_thesis": "Provides multi-year Omnichannel metrics, customer attrition figures, cross-sell ratios, and proactive credit cycle warnings.",
            "minority_shareholder_alignment_score": 92,
            "minority_shareholder_alignment_verdict": "Strong",
            "minority_shareholder_alignment_thesis": "Long-term multibagger compounding with continuous value creation and regular stock splits / bonus issuances.",
            "key_strengths": [
                "Unrivaled risk-calibrated compounding with industry-best ROA (4.5%+) and ROE (22%+)",
                "Pioneering digital payments and consumer lending technology stack",
                "Proactive risk management and exemplary concall disclosures"
            ],
            "governance_red_flags": []
        }
    }
}

def esg_grade(score: Optional[float]) -> Optional[str]:
    if score is None:
        return None
    for cut, g in ((90, "AAA"), (80, "AA"), (70, "A"), (60, "BBB"), (50, "BB"), (40, "B")):
        if score >= cut:
            return g
    return "CCC"


def mgmt_grade(score: Optional[float]) -> Optional[str]:
    if score is None:
        return None
    for cut, g in ((90, "Gold Standard"), (78, "High Quality"), (60, "Moderate"), (45, "Scrutiny Required")):
        if score >= cut:
            return g
    return "Governance Red Flag"


RISK_BANDS = [(10, "Negligible"), (20, "Low"), (30, "Medium"), (40, "High")]


def risk_band(risk: Optional[float]) -> Optional[str]:
    if risk is None:
        return None
    for cut, name in RISK_BANDS:
        if risk < cut:
            return name
    return "Severe"


def get_esg_and_management_bundle(symbol: str, sector: str = "", yahoo_esg: Optional[Dict[str, Any]] = None,
                                  **_: Any) -> Dict[str, Any]:
    sym = symbol.replace(".NS", "").replace(".BO", "").strip().upper()
    reg = INDIAN_EQUITIES_ESG_MGMT_REGISTRY.get(sym)
    y = yahoo_esg or {}

    esg: Dict[str, Any] = {"symbol": sym, "available": False, "sources": []}
    if y.get("totalEsg") is not None:
        risk = y["totalEsg"]
        esg.update({
            "available": True,
            "risk_score": round(risk, 1),
            "risk_band": risk_band(risk),
            "risk_pillars": {
                "environment": y.get("environmentScore"),
                "social": y.get("socialScore"),
                "governance": y.get("governanceScore"),
            },
            "controversy_level": y.get("highestControversy"),
            "peer_group": y.get("peerGroup"),
            "percentile": y.get("percentile"),
            "rating_period": f"{int(y['ratingMonth'])}/{int(y['ratingYear'])}" if y.get("ratingYear") and y.get("ratingMonth") else None,
            "esg_score": max(0, min(100, round(100 - 2 * risk))),
        })
        esg["sources"].append("Sustainalytics ESG risk via Yahoo Finance")
    if reg:
        esg.update({
            "available": True,
            "pillars": reg["pillars"],
            "curated_score": reg["esg_score"],
            "curated_grade": reg["esg_grade"],
        })
        esg.setdefault("esg_score", reg["esg_score"])
        esg["sources"].append("Hand-curated BRSR profile (manual entry, verify against latest filing)")
    esg["esg_grade"] = esg_grade(esg.get("esg_score"))
    esg["is_verified"] = y.get("totalEsg") is not None  # third-party data, not manual
    if not esg["available"]:
        esg["note"] = "No ESG data published for this company on Yahoo Finance and no curated profile. See the BRSR link."

    mgmt: Dict[str, Any] = {"symbol": sym, "available": False}
    if reg:
        mgmt = {
            "symbol": sym, "available": True,
            "mgmt_score": reg["mgmt_score"], "mgmt_grade": reg["mgmt_grade"],
            "qualitative": reg["management_qualitative"],
            "source": "Hand-curated assessment (subjective, manual entry)",
        }
    else:
        mgmt["note"] = "No management-quality assessment for this company."
    return {"esg": esg, "management": mgmt}
