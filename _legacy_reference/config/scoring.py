"""Starting engineering weights and decision thresholds.

These are provisional until historical calibration is completed.
"""
PILLAR_WEIGHTS = {
    "technical": 0.15,
    "fundamental": 0.20,
    "quantitative": 0.15,
    "news": 0.10,
    "industry": 0.10,
    "macro": 0.05,
    "risk": 0.10,
    "concall": 0.075,
    "esg": 0.075,
}

BUY_THRESHOLD = 75.0
WATCH_THRESHOLD = 55.0
