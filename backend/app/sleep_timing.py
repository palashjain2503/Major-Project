from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any, Iterable

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt


STAGE_LABELS = ["Wake", "N1", "N2", "N3", "REM"]
SLEEP_STAGES = {"N1", "N2", "N3", "REM"}
DEFAULT_EPOCH_DURATION_SECONDS = 30
DEFAULT_SUSTAINED_MINUTES = 10
DEFAULT_MINIMUM_SLEEP_FRACTION = 0.8
DEFAULT_MINIMUM_WAKE_FRACTION = 0.8
MINUTES_PER_DAY = 24 * 60


@dataclass(frozen=True)
class TransitionPoint:
    index: int
    minutes_from_sequence_start: float
    minutes_from_recording_start: float
    clock_time_minutes: float | None = None


def _safe_int(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _parse_datetime(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.replace(tzinfo=None)
    if isinstance(value, date):
        return datetime.combine(value, time.min)
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            parsed = datetime.fromisoformat(text)
        except ValueError:
            return None
        return parsed.replace(tzinfo=None)
    return None


def time_to_minutes(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float, np.integer, np.floating)):
        return float(value) % MINUTES_PER_DAY
    if isinstance(value, datetime):
        return value.hour * 60 + value.minute + value.second / 60.0
    if isinstance(value, time):
        return value.hour * 60 + value.minute + value.second / 60.0
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        if ("T" in text) or (":" in text and "-" in text[:10]):
            parsed_dt = _parse_datetime(text)
            if parsed_dt is not None:
                return time_to_minutes(parsed_dt)
        for fmt in ("%H:%M:%S", "%H:%M", "%I:%M %p", "%I:%M:%S %p"):
            try:
                parsed_time = datetime.strptime(text, fmt).time()
                return time_to_minutes(parsed_time)
            except ValueError:
                continue
    return None


def minutes_to_time(minutes: Any) -> str | None:
    if minutes is None:
        return None
    try:
        total_minutes = float(minutes) % MINUTES_PER_DAY
    except (TypeError, ValueError):
        return None
    hours = int(total_minutes // 60) % 24
    mins = int(round(total_minutes % 60))
    if mins == 60:
        mins = 0
        hours = (hours + 1) % 24
    return f"{hours:02d}:{mins:02d}"


def minutes_to_12h(minutes: Any) -> str | None:
    clock = minutes_to_time(minutes)
    if clock is None:
        return None
    hours, mins = [int(part) for part in clock.split(":")]
    suffix = "AM"
    display_hour = hours
    if hours == 0:
        display_hour = 12
    elif hours >= 12:
        suffix = "PM"
        display_hour = hours - 12 if hours > 12 else 12
    return f"{display_hour:02d}:{mins:02d} {suffix}"


def circular_mean_time(values: Iterable[Any]) -> float | None:
    minutes = []
    for value in values:
        converted = time_to_minutes(value)
        if converted is not None:
            minutes.append(converted % MINUTES_PER_DAY)
    if not minutes:
        return None
    angles = np.asarray(minutes, dtype=float) * (2.0 * math.pi / MINUTES_PER_DAY)
    sin_mean = float(np.mean(np.sin(angles)))
    cos_mean = float(np.mean(np.cos(angles)))
    if abs(sin_mean) < 1e-12 and abs(cos_mean) < 1e-12:
        return None
    angle = math.atan2(sin_mean, cos_mean)
    result = float(angle * MINUTES_PER_DAY / (2.0 * math.pi)) % MINUTES_PER_DAY
    if abs(result) < 1e-9 or abs(result - MINUTES_PER_DAY) < 1e-9:
        return 0.0
    return result


def circular_std_minutes(values: Iterable[Any]) -> float | None:
    minutes = []
    for value in values:
        converted = time_to_minutes(value)
        if converted is not None:
            minutes.append(converted % MINUTES_PER_DAY)
    if len(minutes) < 2:
        return None
    angles = np.asarray(minutes, dtype=float) * (2.0 * math.pi / MINUTES_PER_DAY)
    sin_mean = float(np.mean(np.sin(angles)))
    cos_mean = float(np.mean(np.cos(angles)))
    r = math.sqrt(sin_mean * sin_mean + cos_mean * cos_mean)
    if r <= 0:
        return None
    circular_std_radians = math.sqrt(max(0.0, -2.0 * math.log(r)))
    return float(circular_std_radians * MINUTES_PER_DAY / (2.0 * math.pi))


def circular_difference_minutes(reference: Any, value: Any) -> float | None:
    ref_minutes = time_to_minutes(reference)
    val_minutes = time_to_minutes(value)
    if ref_minutes is None or val_minutes is None:
        return None
    diff = (float(val_minutes) - float(ref_minutes) + MINUTES_PER_DAY / 2.0) % MINUTES_PER_DAY
    return float(diff - MINUTES_PER_DAY / 2.0)


def _canonical_stage_label(value: Any, class_names: list[str] | None = None) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            return None
        lowered = stripped.lower()
        canonical = {
            "wake": "Wake",
            "w": "Wake",
            "n1": "N1",
            "s1": "N1",
            "stage1": "N1",
            "stage 1": "N1",
            "n2": "N2",
            "s2": "N2",
            "stage2": "N2",
            "stage 2": "N2",
            "n3": "N3",
            "s3": "N3",
            "stage3": "N3",
            "stage 3": "N3",
            "rem": "REM",
            "r": "REM",
        }
        if lowered in canonical:
            return canonical[lowered]
        if class_names:
            for name in class_names:
                if str(name).strip().lower() == lowered:
                    return str(name)
        for label in STAGE_LABELS:
            if label.lower() == lowered:
                return label
        return None
    if isinstance(value, (int, np.integer)):
        index = int(value)
        if class_names and 0 <= index < len(class_names):
            return str(class_names[index])
        if 0 <= index < len(STAGE_LABELS):
            return STAGE_LABELS[index]
    return None


def normalize_stage_sequence(sequence: Any, class_names: list[str] | None = None) -> dict[str, Any]:
    if sequence is None:
        raise ValueError("stage_sequence is required")
    if isinstance(sequence, dict):
        if "stage_sequence" in sequence:
            sequence = sequence["stage_sequence"]
        elif "predicted_classes" in sequence:
            sequence = sequence["predicted_classes"]
        elif "labels" in sequence:
            sequence = sequence["labels"]
        else:
            raise ValueError("stage_sequence is required")
    if isinstance(sequence, (str, bytes)):
        raise ValueError("stage_sequence must be an array, not a string")
    if not isinstance(sequence, Iterable):
        raise ValueError("stage_sequence must be an array")

    normalized: list[str | None] = []
    invalid = 0
    for value in sequence:
        label = _canonical_stage_label(value, class_names=class_names)
        if label is None:
            invalid += 1
        normalized.append(label)

    return {
        "sequence": normalized,
        "invalid_epoch_count": invalid,
        "recognized_epoch_count": len(normalized) - invalid,
    }


def _contiguous_runs(sequence: list[str | None], predicate) -> list[tuple[int, int]]:
    runs: list[tuple[int, int]] = []
    start = None
    for idx, label in enumerate(sequence):
        if predicate(label):
            if start is None:
                start = idx
        elif start is not None:
            runs.append((start, idx))
            start = None
    if start is not None:
        runs.append((start, len(sequence)))
    return runs


def _find_sustained_transition(
    sequence: list[str | None],
    sustained_minutes: int = DEFAULT_SUSTAINED_MINUTES,
    epoch_duration_seconds: int = DEFAULT_EPOCH_DURATION_SECONDS,
    threshold_label_predicate=None,
    minimum_fraction: float = 0.8,
    search_from_end: bool = False,
) -> TransitionPoint | None:
    if not sequence:
        return None

    window_epochs = max(1, int(math.ceil((sustained_minutes * 60.0) / float(epoch_duration_seconds))))
    epoch_minutes = float(epoch_duration_seconds) / 60.0

    runs: list[tuple[int, int]] = []
    start_index = None
    for idx, label in enumerate(sequence):
        is_match = threshold_label_predicate is not None and threshold_label_predicate(label)
        if is_match:
            if start_index is None:
                start_index = idx
        elif start_index is not None:
            runs.append((start_index, idx))
            start_index = None
    if start_index is not None:
        runs.append((start_index, len(sequence)))

    if search_from_end:
        runs = list(reversed(runs))

    for run_start, run_end in runs:
        run_length = run_end - run_start
        if run_length < window_epochs:
            continue

        run_fraction = 1.0
        if threshold_label_predicate is not None:
            recognized = [label for label in sequence[run_start:run_end] if label is not None]
            if recognized:
                matches = sum(1 for label in recognized if threshold_label_predicate(label))
                run_fraction = matches / float(len(recognized))
                if run_fraction < minimum_fraction:
                    continue

        return TransitionPoint(
            index=run_start,
            minutes_from_sequence_start=run_start * epoch_minutes,
            minutes_from_recording_start=run_start * epoch_minutes,
        )

    indices = range(0, len(sequence) - window_epochs + 1)
    if search_from_end:
        indices = range(len(sequence) - window_epochs, -1, -1)

    for start_index in indices:
        window = sequence[start_index : start_index + window_epochs]
        recognized = [label for label in window if label is not None]
        if not recognized:
            continue
        fraction = 0.0
        if threshold_label_predicate is not None:
            matches = sum(1 for label in recognized if threshold_label_predicate(label))
            fraction = matches / float(len(recognized))
        if fraction >= minimum_fraction:
            return TransitionPoint(
                index=start_index,
                minutes_from_sequence_start=start_index * epoch_minutes,
                minutes_from_recording_start=start_index * epoch_minutes,
            )

    fallback_candidates: list[tuple[int, int]] = []
    for run_start, run_end in runs:
        recognized = [label for label in sequence[run_start:run_end] if label is not None]
        if not recognized:
            continue
        matches = sum(1 for label in recognized if threshold_label_predicate is None or threshold_label_predicate(label))
        if matches <= 0:
            continue
        fallback_candidates.append((run_start, run_end))

    if fallback_candidates:
        fallback_start, fallback_end = max(
            fallback_candidates,
            key=lambda pair: (pair[1] - pair[0], pair[0] if not search_from_end else 0),
        )
        if search_from_end:
            fallback_start, fallback_end = max(
                fallback_candidates,
                key=lambda pair: (pair[1] - pair[0], pair[0]),
            )
        return TransitionPoint(
            index=fallback_start,
            minutes_from_sequence_start=fallback_start * epoch_minutes,
            minutes_from_recording_start=fallback_start * epoch_minutes,
        )

    return None


def calculate_sleep_onset(
    stage_sequence: Any,
    epoch_duration_seconds: int = DEFAULT_EPOCH_DURATION_SECONDS,
    sustained_minutes: int = DEFAULT_SUSTAINED_MINUTES,
    minimum_sleep_fraction: float = DEFAULT_MINIMUM_SLEEP_FRACTION,
) -> TransitionPoint | None:
    normalized = normalize_stage_sequence(stage_sequence)
    return _find_sustained_transition(
        normalized["sequence"],
        sustained_minutes=sustained_minutes,
        epoch_duration_seconds=epoch_duration_seconds,
        threshold_label_predicate=lambda label: label in SLEEP_STAGES,
        minimum_fraction=minimum_sleep_fraction,
        search_from_end=False,
    )


def calculate_final_awakening(
    stage_sequence: Any,
    epoch_duration_seconds: int = DEFAULT_EPOCH_DURATION_SECONDS,
    sustained_minutes: int = DEFAULT_SUSTAINED_MINUTES,
    minimum_wake_fraction: float = DEFAULT_MINIMUM_WAKE_FRACTION,
) -> TransitionPoint | None:
    normalized = normalize_stage_sequence(stage_sequence)
    return _find_sustained_transition(
        normalized["sequence"],
        sustained_minutes=sustained_minutes,
        epoch_duration_seconds=epoch_duration_seconds,
        threshold_label_predicate=lambda label: label == "Wake",
        minimum_fraction=minimum_wake_fraction,
        search_from_end=True,
    )


def _window_bounds(
    sequence_length: int,
    onset_index: int | None,
    final_awakening_index: int | None,
) -> tuple[int, int]:
    start_index = 0 if onset_index is None else max(0, int(onset_index))
    if final_awakening_index is None:
        end_index = sequence_length
    else:
        end_index = min(sequence_length, max(start_index, int(final_awakening_index)))
    return start_index, end_index


def _stage_counts_within_window(sequence: list[str | None], start_index: int, end_index: int) -> dict[str, int]:
    counts = {stage: 0 for stage in STAGE_LABELS}
    for label in sequence[start_index:end_index]:
        if label in counts:
            counts[label] += 1
    return counts


def _count_awakenings(sequence: list[str | None], start_index: int, end_index: int) -> int:
    awakenings = 0
    in_wake = False
    for label in sequence[start_index:end_index]:
        is_wake = label == "Wake"
        if is_wake and not in_wake:
            awakenings += 1
            in_wake = True
        elif not is_wake:
            in_wake = False
    return awakenings


def _midpoint_minutes(start_minutes: float | None, end_minutes: float | None) -> float | None:
    if start_minutes is None or end_minutes is None:
        return None
    start = float(start_minutes) % MINUTES_PER_DAY
    end = float(end_minutes) % MINUTES_PER_DAY
    span = (end - start) % MINUTES_PER_DAY
    return float((start + span / 2.0) % MINUTES_PER_DAY)


def _format_clock_from_recording_start(
    recording_start_datetime: datetime | None,
    minutes_from_recording_start: float | None,
) -> str | None:
    if minutes_from_recording_start is None:
        return None
    if recording_start_datetime is None:
        return minutes_to_time(minutes_from_recording_start)
    absolute = recording_start_datetime + timedelta(minutes=float(minutes_from_recording_start))
    return absolute.strftime("%H:%M")


def _serialize_clock_fields(
    recording_start_datetime: datetime | None,
    onset_minutes_from_recording_start: float | None,
    final_minutes_from_recording_start: float | None,
    midpoint_minutes_from_recording_start: float | None,
) -> dict[str, Any]:
    return {
        "sleep_onset": _format_clock_from_recording_start(
            recording_start_datetime,
            onset_minutes_from_recording_start,
        ),
        "final_awakening": _format_clock_from_recording_start(
            recording_start_datetime,
            final_minutes_from_recording_start,
        ),
        "sleep_midpoint": _format_clock_from_recording_start(
            recording_start_datetime,
            midpoint_minutes_from_recording_start,
        ),
    }


def estimate_chronotype(
    sleep_midpoint_minutes: float | None,
    population_mean_minutes: float | None = None,
    population_std_minutes: float | None = None,
    thresholds: dict[str, Any] | None = None,
) -> dict[str, Any]:
    thresholds = thresholds or {}
    if sleep_midpoint_minutes is None:
        return {
            "chronotype": None,
            "chronotype_index": None,
            "chronotype_method": "insufficient_data",
        }

    chronotype_index = None
    if population_mean_minutes is not None and population_std_minutes not in (None, 0):
        chronotype_index = circular_difference_minutes(population_mean_minutes, sleep_midpoint_minutes)
        chronotype_index = float(chronotype_index / float(population_std_minutes)) if chronotype_index is not None else None

    if chronotype_index is not None:
        if chronotype_index <= float(thresholds.get("early_z", -0.75)):
            chronotype = "Early"
        elif chronotype_index >= float(thresholds.get("late_z", 0.75)):
            chronotype = "Late"
        else:
            chronotype = "Intermediate"
    else:
        early_cutoff = time_to_minutes(thresholds.get("early_cutoff", "03:00")) or 180.0
        late_cutoff = time_to_minutes(thresholds.get("late_cutoff", "05:00")) or 300.0
        midpoint = float(sleep_midpoint_minutes) % MINUTES_PER_DAY
        if midpoint < early_cutoff:
            chronotype = "Early"
        elif midpoint >= late_cutoff:
            chronotype = "Late"
        else:
            chronotype = "Intermediate"

    return {
        "chronotype": chronotype,
        "chronotype_index": chronotype_index,
        "chronotype_method": "population_index" if chronotype_index is not None else "habitual_midpoint",
    }


def build_interpretation(analysis: dict[str, Any]) -> str:
    midpoint = analysis.get("sleep_midpoint")
    efficiency = analysis.get("sleep_efficiency_percent")
    waso = analysis.get("waso_minutes")
    variability = analysis.get("sleep_midpoint_variability_minutes")

    parts = []
    if midpoint:
        chronotype = analysis.get("chronotype")
        if chronotype:
            parts.append(f"Your estimated sleep midpoint was {midpoint}, which suggests an {chronotype.lower()} sleep timing pattern.")
        else:
            parts.append(f"Your estimated sleep midpoint was {midpoint}.")
    if efficiency is not None:
        parts.append(f"Sleep efficiency was {float(efficiency):.1f}%, with {int(round(float(waso or 0)))} minutes of wake after sleep onset.")
    if variability is not None:
        parts.append(f"Across nights, sleep midpoint variability was about {int(round(float(variability)))} minutes.")
    if not parts:
        return "No reliable sleep timing estimate could be derived from the available stage sequence."
    return " ".join(parts)


def analyze_sleep_sequence(
    stage_sequence: Any,
    epoch_duration_seconds: int = DEFAULT_EPOCH_DURATION_SECONDS,
    sustained_sleep_minutes: int = DEFAULT_SUSTAINED_MINUTES,
    sustained_wake_minutes: int = DEFAULT_SUSTAINED_MINUTES,
    minimum_sleep_fraction: float = DEFAULT_MINIMUM_SLEEP_FRACTION,
    minimum_wake_fraction: float = DEFAULT_MINIMUM_WAKE_FRACTION,
    recording_start_time: Any = None,
    start_offset_epochs: int = 0,
    class_names: list[str] | None = None,
    population_mean_minutes: float | None = None,
    population_std_minutes: float | None = None,
    chronotype_thresholds: dict[str, Any] | None = None,
    analysis_type: str = "predicted",
) -> dict[str, Any]:
    normalized = normalize_stage_sequence(stage_sequence, class_names=class_names)
    sequence = normalized["sequence"]
    total_epochs = len(sequence)
    epoch_minutes = float(epoch_duration_seconds) / 60.0
    recording_start_datetime = _parse_datetime(recording_start_time)

    onset = calculate_sleep_onset(
        sequence,
        epoch_duration_seconds=epoch_duration_seconds,
        sustained_minutes=sustained_sleep_minutes,
        minimum_sleep_fraction=minimum_sleep_fraction,
    )
    final_awakening = calculate_final_awakening(
        sequence,
        epoch_duration_seconds=epoch_duration_seconds,
        sustained_minutes=sustained_wake_minutes,
        minimum_wake_fraction=minimum_wake_fraction,
    )

    onset_index = onset.index if onset is not None else None
    final_index = final_awakening.index if final_awakening is not None else None
    window_start, window_end = _window_bounds(total_epochs, onset_index, final_index)

    stage_counts = _stage_counts_within_window(sequence, window_start, window_end)
    total_window_epochs = max(0, window_end - window_start)
    total_window_minutes = total_window_epochs * epoch_minutes
    stage_durations_minutes = {
        stage: float(count * epoch_minutes) for stage, count in stage_counts.items()
    }
    recognized_minutes = sum(stage_durations_minutes.values())
    wake_minutes = stage_durations_minutes.get("Wake", 0.0)
    total_sleep_minutes = recognized_minutes - wake_minutes
    sleep_efficiency = (total_sleep_minutes / recognized_minutes * 100.0) if recognized_minutes > 0 else None
    awakenings = _count_awakenings(sequence, window_start, window_end)

    onset_minutes_from_recording_start = None
    final_minutes_from_recording_start = None
    midpoint_minutes_from_recording_start = None
    midpoint_clock_minutes = None
    if onset_index is not None:
        onset_minutes_from_recording_start = (start_offset_epochs + onset_index) * epoch_minutes
    if final_index is not None:
        final_minutes_from_recording_start = (start_offset_epochs + final_index) * epoch_minutes
    if onset_minutes_from_recording_start is not None and final_minutes_from_recording_start is not None:
        midpoint_minutes_from_recording_start = (
            onset_minutes_from_recording_start
            + (final_minutes_from_recording_start - onset_minutes_from_recording_start) / 2.0
        )
        midpoint_clock_minutes = _midpoint_minutes(
            onset_minutes_from_recording_start,
            final_minutes_from_recording_start,
        )

    chronotype = estimate_chronotype(
        midpoint_clock_minutes,
        population_mean_minutes=population_mean_minutes,
        population_std_minutes=population_std_minutes,
        thresholds=chronotype_thresholds,
    )

    analysis = {
        "analysis_type": analysis_type,
        "epoch_duration_seconds": epoch_duration_seconds,
        "skipped_initial_epochs": int(start_offset_epochs),
        "recording_duration_minutes": float(total_epochs * epoch_minutes),
        "time_in_bed_minutes": float(total_window_minutes),
        "total_sleep_time_minutes": float(total_sleep_minutes),
        "waso_minutes": float(wake_minutes),
        "sleep_efficiency_percent": float(sleep_efficiency) if sleep_efficiency is not None else None,
        "number_of_awakenings": int(awakenings),
        "stage_durations_minutes": stage_durations_minutes,
        "stage_percentages": {
            stage: (float(minutes) / total_window_minutes * 100.0) if total_window_minutes > 0 else 0.0
            for stage, minutes in stage_durations_minutes.items()
        },
        "sleep_onset_minutes_from_recording_start": onset_minutes_from_recording_start,
        "final_awakening_minutes_from_recording_start": final_minutes_from_recording_start,
        "sleep_midpoint_minutes_from_recording_start": midpoint_minutes_from_recording_start,
        "sleep_onset_clock": _format_clock_from_recording_start(
            recording_start_datetime,
            onset_minutes_from_recording_start,
        ),
        "final_awakening_clock": _format_clock_from_recording_start(
            recording_start_datetime,
            final_minutes_from_recording_start,
        ),
        "sleep_midpoint_clock": _format_clock_from_recording_start(
            recording_start_datetime,
            midpoint_minutes_from_recording_start,
        ),
        "sleep_midpoint_minutes": midpoint_clock_minutes,
        "recording_start_time": recording_start_datetime.isoformat() if recording_start_datetime else None,
        "invalid_epoch_count": int(normalized["invalid_epoch_count"]),
        "recognized_epoch_count": int(normalized["recognized_epoch_count"]),
        "class_names": class_names or STAGE_LABELS,
        "start_offset_epochs": int(start_offset_epochs),
        "sleep_onset": _format_clock_from_recording_start(recording_start_datetime, onset_minutes_from_recording_start),
        "final_awakening": _format_clock_from_recording_start(recording_start_datetime, final_minutes_from_recording_start),
        "sleep_midpoint": _format_clock_from_recording_start(recording_start_datetime, midpoint_minutes_from_recording_start),
        "chronotype": chronotype.get("chronotype"),
        "chronotype_index": chronotype.get("chronotype_index"),
        "chronotype_method": chronotype.get("chronotype_method"),
        "limitations": [
            "Preliminary chronotype is estimated from observed sleep timing.",
            "This is not a clinical diagnosis.",
            "Single-night recordings provide weaker evidence than multi-night recordings.",
        ],
    }

    if onset is None or final_awakening is None:
        analysis.update(
            {
                "sleep_onset": None,
                "sleep_onset_clock": None,
                "sleep_onset_minutes_from_recording_start": None,
                "final_awakening": None,
                "final_awakening_clock": None,
                "final_awakening_minutes_from_recording_start": None,
                "sleep_midpoint": None,
                "sleep_midpoint_clock": None,
                "sleep_midpoint_minutes": None,
                "sleep_midpoint_minutes_from_recording_start": None,
                "chronotype": None,
                "chronotype_index": None,
                "chronotype_method": "insufficient_data",
                "time_in_bed_minutes": 0.0,
                "total_sleep_time_minutes": 0.0,
                "waso_minutes": 0.0,
                "sleep_efficiency_percent": None,
                "interpretation": "No reliable sustained sleep window could be identified from the available stage sequence.",
            }
        )
    else:
        analysis["interpretation"] = build_interpretation(analysis)

    return analysis


def analyze_multiple_nights(
    nights: list[dict[str, Any]],
    epoch_duration_seconds: int = DEFAULT_EPOCH_DURATION_SECONDS,
    sustained_sleep_minutes: int = DEFAULT_SUSTAINED_MINUTES,
    sustained_wake_minutes: int = DEFAULT_SUSTAINED_MINUTES,
    minimum_sleep_fraction: float = DEFAULT_MINIMUM_SLEEP_FRACTION,
    minimum_wake_fraction: float = DEFAULT_MINIMUM_WAKE_FRACTION,
    chronotype_thresholds: dict[str, Any] | None = None,
    population_mean_minutes: float | None = None,
    population_std_minutes: float | None = None,
) -> dict[str, Any]:
    analyses = []
    for night in nights:
        analysis = analyze_sleep_sequence(
            night.get("stage_sequence") or night.get("predicted_classes") or night.get("labels"),
            epoch_duration_seconds=night.get("epoch_duration_seconds", epoch_duration_seconds),
            sustained_sleep_minutes=night.get("sustained_sleep_minutes", sustained_sleep_minutes),
            sustained_wake_minutes=night.get("sustained_wake_minutes", sustained_wake_minutes),
            minimum_sleep_fraction=night.get("minimum_sleep_fraction", minimum_sleep_fraction),
            minimum_wake_fraction=night.get("minimum_wake_fraction", minimum_wake_fraction),
            recording_start_time=night.get("recording_start_time") or night.get("sleep_start_time"),
            start_offset_epochs=_safe_int(night.get("start_offset_epochs", 0)) or 0,
            class_names=night.get("class_names"),
            population_mean_minutes=population_mean_minutes,
            population_std_minutes=population_std_minutes,
            chronotype_thresholds=chronotype_thresholds,
            analysis_type=night.get("analysis_type", "predicted"),
        )
        if night.get("sleep_date"):
            analysis["sleep_date"] = night.get("sleep_date")
        if night.get("night_id"):
            analysis["night_id"] = night.get("night_id")
        analyses.append(analysis)

    onset_times = [item.get("sleep_onset_minutes_from_recording_start") for item in analyses if item.get("sleep_onset_minutes_from_recording_start") is not None]
    awakening_times = [item.get("final_awakening_minutes_from_recording_start") for item in analyses if item.get("final_awakening_minutes_from_recording_start") is not None]
    midpoints = [item.get("sleep_midpoint_minutes") for item in analyses if item.get("sleep_midpoint_minutes") is not None]
    tst_values = [item.get("total_sleep_time_minutes") for item in analyses if item.get("total_sleep_time_minutes") is not None]
    efficiency_values = [item.get("sleep_efficiency_percent") for item in analyses if item.get("sleep_efficiency_percent") is not None]

    def _mean(values: list[Any]) -> float | None:
        cleaned = [float(value) for value in values if value is not None]
        if not cleaned:
            return None
        return float(np.mean(cleaned))

    def _mean_stage_percent(stage: str) -> float | None:
        values = [analysis.get("stage_percentages", {}).get(stage) for analysis in analyses]
        return _mean(values)

    summary_midpoint = circular_mean_time(midpoints)
    summary_onset = circular_mean_time(onset_times)
    summary_awakening = circular_mean_time(awakening_times)
    summary_chronotype = estimate_chronotype(
        summary_midpoint,
        population_mean_minutes=population_mean_minutes,
        population_std_minutes=population_std_minutes,
        thresholds=chronotype_thresholds,
    )

    summary = {
        "nights_count": len(analyses),
        "mean_sleep_onset": minutes_to_time(summary_onset),
        "mean_final_awakening": minutes_to_time(summary_awakening),
        "mean_sleep_midpoint": minutes_to_time(summary_midpoint),
        "sleep_midpoint_variability_minutes": circular_std_minutes(midpoints),
        "sleep_onset_variability_minutes": circular_std_minutes(onset_times),
        "awakening_time_variability_minutes": circular_std_minutes(awakening_times),
        "mean_tst_minutes": _mean(tst_values),
        "mean_sleep_efficiency_percent": _mean(efficiency_values),
        "mean_stage_percentages": {stage: _mean_stage_percent(stage) for stage in STAGE_LABELS},
        "chronotype": summary_chronotype.get("chronotype"),
        "chronotype_index": summary_chronotype.get("chronotype_index"),
    }
    summary["interpretation"] = build_interpretation({
        "sleep_midpoint": summary["mean_sleep_midpoint"],
        "sleep_efficiency_percent": summary["mean_sleep_efficiency_percent"],
        "waso_minutes": None,
        "chronotype": summary["chronotype"],
        "sleep_midpoint_variability_minutes": summary["sleep_midpoint_variability_minutes"],
    })

    return {
        "nights": analyses,
        "summary": summary,
    }


def _plot_stage_series(ax, stage_sequence: list[str | None], epoch_duration_seconds: int) -> None:
    stage_values = {"Wake": 0, "N1": 1, "N2": 2, "N3": 3, "REM": 4}
    numeric = [stage_values.get(label, np.nan) for label in stage_sequence]
    times = np.arange(len(stage_sequence)) * (epoch_duration_seconds / 60.0)
    ax.step(times, numeric, where="post", color="#1f2937", linewidth=1.5)
    ax.set_yticks(list(stage_values.values()))
    ax.set_yticklabels(STAGE_LABELS)
    ax.set_xlabel("Minutes")
    ax.set_ylabel("Stage")
    ax.grid(axis="x", linestyle="--", alpha=0.25)


def plot_hypnogram(
    stage_sequence: Any,
    epoch_duration_seconds: int = DEFAULT_EPOCH_DURATION_SECONDS,
    output_path: str | Path | None = None,
    onset_index: int | None = None,
    final_awakening_index: int | None = None,
    midpoint_minutes: float | None = None,
    title: str = "Hypnogram",
) -> plt.Figure:
    normalized = normalize_stage_sequence(stage_sequence)
    sequence = normalized["sequence"]
    fig, ax = plt.subplots(figsize=(12, 4))
    _plot_stage_series(ax, sequence, epoch_duration_seconds)
    ax.set_title(title)

    if onset_index is not None:
        ax.axvline(onset_index * epoch_duration_seconds / 60.0, color="#16a34a", linestyle="--", label="Sleep onset")
    if final_awakening_index is not None:
        ax.axvline(final_awakening_index * epoch_duration_seconds / 60.0, color="#dc2626", linestyle="--", label="Final awakening")
    if midpoint_minutes is not None:
        ax.axvline(midpoint_minutes, color="#7c3aed", linestyle=":", label="Sleep midpoint")

    ax.legend(loc="upper right", ncol=2, frameon=False)
    fig.tight_layout()
    if output_path is not None:
        fig.savefig(output_path, dpi=160, bbox_inches="tight")
    return fig


def plot_sleep_stage_distribution(
    stage_percentages: dict[str, Any],
    stage_durations_minutes: dict[str, Any],
    output_path: str | Path | None = None,
) -> plt.Figure:
    fig, ax = plt.subplots(figsize=(10, 4))
    x_positions = np.arange(len(STAGE_LABELS))
    values = [float(stage_percentages.get(stage, 0.0)) for stage in STAGE_LABELS]
    durations = [float(stage_durations_minutes.get(stage, 0.0)) for stage in STAGE_LABELS]
    bars = ax.bar(x_positions, values, color=["#f97316", "#fdba74", "#1f4e79", "#14532d", "#60a5fa"])
    ax.set_xticks(x_positions)
    ax.set_xticklabels(STAGE_LABELS)
    ax.set_ylabel("Percent")
    ax.set_ylim(0, max(100.0, max(values or [0]) * 1.2))
    for bar, value, duration in zip(bars, values, durations):
        ax.text(bar.get_x() + bar.get_width() / 2.0, bar.get_height() + 1, f"{value:.1f}%\n{duration:.0f} min", ha="center", va="bottom", fontsize=9)
    ax.set_title("Sleep-stage distribution")
    fig.tight_layout()
    if output_path is not None:
        fig.savefig(output_path, dpi=160, bbox_inches="tight")
    return fig


def plot_sleep_architecture(
    stage_sequence: Any,
    epoch_duration_seconds: int = DEFAULT_EPOCH_DURATION_SECONDS,
    output_path: str | Path | None = None,
) -> plt.Figure:
    normalized = normalize_stage_sequence(stage_sequence)
    sequence = normalized["sequence"]
    fig, ax = plt.subplots(figsize=(12, 2.8))
    _plot_stage_series(ax, sequence, epoch_duration_seconds)
    ax.set_title("Sleep architecture timeline")
    fig.tight_layout()
    if output_path is not None:
        fig.savefig(output_path, dpi=160, bbox_inches="tight")
    return fig


def plot_multi_night_midpoint(nights: list[dict[str, Any]], output_path: str | Path | None = None) -> plt.Figure:
    fig, ax = plt.subplots(figsize=(11, 4))
    labels = [night.get("sleep_date") or night.get("night_id") or f"Night {idx + 1}" for idx, night in enumerate(nights)]
    values = [time_to_minutes(night.get("sleep_midpoint") or night.get("sleep_midpoint_clock") or night.get("sleep_midpoint_minutes")) for night in nights]
    x_positions = np.arange(len(labels))
    ax.plot(x_positions, values, marker="o", color="#7c3aed", linewidth=2)
    ax.set_xticks(x_positions)
    ax.set_xticklabels(labels, rotation=20, ha="right")
    ax.set_ylabel("Minutes past midnight")
    ax.set_title("Multi-night sleep midpoint")
    fig.tight_layout()
    if output_path is not None:
        fig.savefig(output_path, dpi=160, bbox_inches="tight")
    return fig


def plot_multi_night_timing(nights: list[dict[str, Any]], output_path: str | Path | None = None) -> plt.Figure:
    fig, ax = plt.subplots(figsize=(11, 4))
    labels = [night.get("sleep_date") or night.get("night_id") or f"Night {idx + 1}" for idx, night in enumerate(nights)]
    onset_values = [time_to_minutes(night.get("sleep_onset") or night.get("sleep_onset_clock") or night.get("sleep_onset_minutes_from_recording_start")) for night in nights]
    awakening_values = [time_to_minutes(night.get("final_awakening") or night.get("final_awakening_clock") or night.get("final_awakening_minutes_from_recording_start")) for night in nights]
    x_positions = np.arange(len(labels))
    ax.plot(x_positions, onset_values, marker="o", color="#16a34a", label="Sleep onset")
    ax.plot(x_positions, awakening_values, marker="o", color="#dc2626", label="Final awakening")
    ax.set_xticks(x_positions)
    ax.set_xticklabels(labels, rotation=20, ha="right")
    ax.set_ylabel("Minutes past midnight")
    ax.set_title("Multi-night sleep timing")
    ax.legend(frameon=False)
    fig.tight_layout()
    if output_path is not None:
        fig.savefig(output_path, dpi=160, bbox_inches="tight")
    return fig


def plot_sleep_metrics_dashboard(analysis: dict[str, Any], output_path: str | Path | None = None) -> plt.Figure:
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.axis("off")
    cards = [
        ("TST", f"{analysis.get('total_sleep_time_minutes', 0):.0f} min"),
        ("Efficiency", f"{analysis.get('sleep_efficiency_percent', 0):.1f}%"),
        ("WASO", f"{analysis.get('waso_minutes', 0):.0f} min"),
        ("Midpoint", analysis.get("sleep_midpoint") or "--"),
        ("N3", f"{analysis.get('stage_percentages', {}).get('N3', 0):.1f}%"),
        ("REM", f"{analysis.get('stage_percentages', {}).get('REM', 0):.1f}%"),
        ("Awakenings", str(analysis.get('number_of_awakenings', 0))),
    ]
    x_positions = [0.02, 0.35, 0.68]
    y_positions = [0.68, 0.34, 0.0]
    idx = 0
    for y in y_positions:
        for x in x_positions:
            if idx >= len(cards):
                break
            title, value = cards[idx]
            rect = plt.Rectangle((x, y), 0.28, 0.24, facecolor="#ffffff", edgecolor="#d1d5db", linewidth=1.2)
            ax.add_patch(rect)
            ax.text(x + 0.04, y + 0.16, title, fontsize=11, weight="bold")
            ax.text(x + 0.04, y + 0.07, value, fontsize=15)
            idx += 1
    fig.tight_layout()
    if output_path is not None:
        fig.savefig(output_path, dpi=160, bbox_inches="tight")
    return fig
