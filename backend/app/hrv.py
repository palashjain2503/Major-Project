"""Heart-rate-variability metrics and workout-intensity classification.

Previously the Fitness page just displayed hardcoded numbers
(RMSSD 46ms, SDNN 58ms, recovery 62). This module actually computes
those values from raw inter-beat-interval (IBI) data, and derives a
simple recovery score and workout-intensity label from real inputs
instead of static text.
"""

from __future__ import annotations

import math
from typing import Any

# Physiologically plausible IBI bounds in milliseconds (~30-200 bpm).
# Anything outside this range is almost certainly a sensor artifact.
MIN_IBI_MS = 300.0
MAX_IBI_MS = 2000.0

# An IBI that jumps more than this fraction from its neighbour is
# treated as an ectopic beat / dropout and discarded (a standard,
# simplified artifact-rejection rule for consumer HRV data).
MAX_SUCCESSIVE_CHANGE_FRACTION = 0.2


def clean_ibi_series(raw_ibi_ms: list[float]) -> list[float]:
    """Drop physiologically implausible values and large single-beat jumps."""
    if not raw_ibi_ms:
        return []

    in_range = [
        float(value)
        for value in raw_ibi_ms
        if isinstance(value, (int, float)) and MIN_IBI_MS <= float(value) <= MAX_IBI_MS
    ]
    if len(in_range) < 2:
        return in_range

    cleaned = [in_range[0]]
    for value in in_range[1:]:
        previous = cleaned[-1]
        if previous > 0 and abs(value - previous) / previous > MAX_SUCCESSIVE_CHANGE_FRACTION:
            continue
        cleaned.append(value)
    return cleaned


def compute_hrv_metrics(raw_ibi_ms: list[float] | None) -> dict[str, Any]:
    """Compute RMSSD, SDNN, mean heart rate, and a 0-100 recovery score.

    RMSSD (root mean square of successive differences) and SDNN
    (standard deviation of NN/IBI intervals) are the two most common
    time-domain HRV metrics. Recovery score here is a simple, explainable
    heuristic mapping RMSSD onto a 0-100 scale against a typical adult
    range (~15ms low recovery, ~100ms+ high recovery) - not a clinical
    or validated score.
    """
    cleaned = clean_ibi_series(raw_ibi_ms or [])
    if len(cleaned) < 3:
        return {
            "rmssd": None,
            "sdnn": None,
            "mean_hr": None,
            "recovery_score": None,
            "usable_beats": len(cleaned),
            "note": "Need at least 3 clean IBI samples to compute HRV.",
        }

    diffs = [cleaned[i + 1] - cleaned[i] for i in range(len(cleaned) - 1)]
    rmssd = math.sqrt(sum(d * d for d in diffs) / len(diffs))

    mean_ibi = sum(cleaned) / len(cleaned)
    variance = sum((value - mean_ibi) ** 2 for value in cleaned) / len(cleaned)
    sdnn = math.sqrt(variance)

    mean_hr = 60000.0 / mean_ibi if mean_ibi > 0 else None

    recovery_score = max(0.0, min(100.0, (rmssd - 15.0) / (100.0 - 15.0) * 100.0))

    return {
        "rmssd": round(rmssd, 2),
        "sdnn": round(sdnn, 2),
        "mean_hr": round(mean_hr, 1) if mean_hr is not None else None,
        "recovery_score": round(recovery_score, 1),
        "usable_beats": len(cleaned),
    }


# Calories burned per minute is a rough but workable proxy for
# metabolic intensity when a device doesn't report heart-rate zones.
_INTENSITY_THRESHOLDS = (
    (4.0, "Rest / Recovery"),
    (7.0, "Light"),
    (11.0, "Moderate"),
    (float("inf"), "Vigorous"),
)


def classify_activity(
    duration_min: float | None,
    calories: float | None,
    recovery_score: float | None = None,
) -> str | None:
    """Rule-based workout-intensity label from duration/calories (+ optional HRV)."""
    if not duration_min or duration_min <= 0 or calories is None:
        return None

    rate = float(calories) / float(duration_min)
    label = "Vigorous"
    for threshold, name in _INTENSITY_THRESHOLDS:
        if rate <= threshold:
            label = name
            break

    # A very low recovery score alongside a nominally light session can
    # indicate the effort was harder on the body than calories alone show.
    if recovery_score is not None and recovery_score < 35 and label == "Rest / Recovery":
        label = "Light"

    return label
