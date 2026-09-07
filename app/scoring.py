from __future__ import annotations

STAGE_ORDER = ["Wake", "N1", "N2", "N3", "REM"]

# General adult target ranges (% of total sleep time). Not a medical
# reference range for any individual - used only to compute a simple,
# explainable composite score.
SLEEP_STAGE_TARGETS = {
    "Wake": (0.0, 10.0),
    "N1": (5.0, 10.0),
    "N2": (45.0, 55.0),
    "N3": (13.0, 23.0),
    "REM": (20.0, 25.0),
}

_STAGE_WEIGHTS = {
    "Wake": 1.6,
    "N1": 0.7,
    "N2": 1.0,
    "N3": 1.4,
    "REM": 1.2,
}


def compute_sleep_score(stage_percentages: dict[str, float]) -> tuple[int, str, dict]:
    deviations = {}
    total_penalty = 0.0

    for stage, (low, high) in SLEEP_STAGE_TARGETS.items():
        value = float(stage_percentages.get(stage, 0.0))
        if value < low:
            diff = low - value
            status = "below"
        elif value > high:
            diff = value - high
            status = "above"
        else:
            diff = 0.0
            status = "within"
        deviations[stage] = {
            "value": value,
            "low": low,
            "high": high,
            "diff": diff,
            "status": status,
        }
        total_penalty += diff * _STAGE_WEIGHTS.get(stage, 1.0)

    score = max(0.0, min(100.0, 100.0 - total_penalty))
    if score >= 85:
        category = "Excellent"
    elif score >= 70:
        category = "Good"
    elif score >= 55:
        category = "Fair"
    else:
        category = "Needs improvement"

    return int(round(score)), category, deviations
