"""Generate and insert sample demo data for presentation/demo purposes.

Every value here is procedurally generated (randomized within
physiologically plausible ranges) and run through the same scoring /
HRV / sentiment functions the live API uses - nothing is a fixed,
hardcoded metric. This only exists so a fresh checkout has something
to show in the dashboard tabs and the hypnogram chart without needing
to manually upload an EDF file or fill in forms first.

Safe to call repeatedly: it checks whether the target user already has
data and skips unless `force=True`.
"""

from __future__ import annotations

import random
from datetime import datetime, timedelta

from .hrv import classify_activity, compute_hrv_metrics
from .scoring import compute_sleep_score
from .sentiment import analyze_sentiment
from .utils import utcnow_iso

DEMO_USER_ID = "demo-user-001"
EPOCH_SECONDS = 30

STAGE_CYCLE_MINUTES = {
    "N1": (2, 6),
    "N2": (15, 35),
    "N3": (10, 30),
    "REM": (8, 25),
}

_ACTIVITIES = ["Run", "Cycle", "Strength", "Yoga", "Swim", "Walk"]

_JOURNAL_BANK = [
    "Felt pretty good today, got through my to-do list without much stress.",
    "Rough night of sleep, dragging a bit but pushed through work.",
    "Really productive day, feeling motivated and calm.",
    "A bit anxious about an upcoming deadline, hard to relax.",
    "Solid workout this morning, mood lifted afterwards.",
    "Tired and a little irritated, small things were annoying today.",
    "Great day overall, spent time outside and felt refreshed.",
    "Stressed about a few things but managed to stay grounded.",
    "Low energy today, feeling a little down and unmotivated.",
    "Balanced day, nothing major, generally content.",
    "Excited about progress on a personal project, feeling optimistic.",
    "Overwhelmed with tasks but grateful for support from friends.",
]


def _generate_hypnogram(rng: random.Random) -> list[str]:
    """Simulate a realistic multi-cycle night as a list of 30s-epoch stage labels."""
    stages: list[str] = []

    # Sleep-onset latency: a stretch of Wake before falling asleep.
    onset_wake_epochs = rng.randint(4, 40)  # 2-20 min
    stages.extend(["Wake"] * onset_wake_epochs)

    num_cycles = rng.randint(3, 5)
    for cycle in range(num_cycles):
        stages.extend(["N1"] * _minutes_to_epochs(rng, *STAGE_CYCLE_MINUTES["N1"]))
        stages.extend(["N2"] * _minutes_to_epochs(rng, *STAGE_CYCLE_MINUTES["N2"]))
        # Deep sleep (N3) is more prominent in earlier cycles, tapering off later.
        if cycle < num_cycles - 1 and rng.random() < 0.85:
            stages.extend(["N3"] * _minutes_to_epochs(rng, *STAGE_CYCLE_MINUTES["N3"]))
            stages.extend(["N2"] * _minutes_to_epochs(rng, 5, 15))
        stages.extend(["REM"] * _minutes_to_epochs(rng, *STAGE_CYCLE_MINUTES["REM"]))

        # Brief awakening between cycles (more likely later in the night).
        if rng.random() < 0.3 + cycle * 0.1:
            stages.extend(["Wake"] * _minutes_to_epochs(rng, 1, 6))

    # Final awakening.
    stages.extend(["Wake"] * rng.randint(2, 10))
    return stages


def _minutes_to_epochs(rng: random.Random, low: int, high: int) -> int:
    minutes = rng.uniform(low, high)
    return max(1, round(minutes * 60 / EPOCH_SECONDS))


def _segments_from_stages(stages: list[str]) -> list[dict]:
    if not stages:
        return []
    segments = []
    start_epoch = 0
    current = stages[0]
    for index in range(1, len(stages) + 1):
        if index == len(stages) or stages[index] != current:
            segments.append(
                {
                    "start_sec": start_epoch * EPOCH_SECONDS,
                    "end_sec": index * EPOCH_SECONDS,
                    "stage": current,
                }
            )
            if index < len(stages):
                current = stages[index]
                start_epoch = index
    return segments


def _stage_percentages(stages: list[str]) -> dict[str, float]:
    total = len(stages) or 1
    counts = {label: 0 for label in ("Wake", "N1", "N2", "N3", "REM")}
    for stage in stages:
        if stage in counts:
            counts[stage] += 1
    return {label: round(count / total * 100, 1) for label, count in counts.items()}


def _count_cycles(stages: list[str]) -> int:
    """Count REM segments as a proxy for the number of completed sleep cycles."""
    cycles = 0
    previous = None
    for stage in stages:
        if stage == "REM" and previous != "REM":
            cycles += 1
        previous = stage
    return cycles


def _sleep_onset_latency_minutes(stages: list[str]) -> float:
    for index, stage in enumerate(stages):
        if stage != "Wake":
            return round(index * EPOCH_SECONDS / 60, 1)
    return round(len(stages) * EPOCH_SECONDS / 60, 1)


def _waso_minutes(stages: list[str]) -> float:
    onset_index = next((i for i, s in enumerate(stages) if s != "Wake"), 0)
    final_index = len(stages) - 1
    for i in range(len(stages) - 1, -1, -1):
        if stages[i] != "Wake":
            final_index = i
            break
    interior = stages[onset_index : final_index + 1]
    wake_epochs = sum(1 for s in interior if s == "Wake")
    return round(wake_epochs * EPOCH_SECONDS / 60, 1)


def _build_sleep_session(rng: random.Random, user_id: str, sleep_date: str) -> dict:
    stages = _generate_hypnogram(rng)
    stage_percentages = _stage_percentages(stages)
    sleep_epochs = sum(1 for s in stages if s != "Wake")
    efficiency = round(sleep_epochs / len(stages) * 100, 1)
    sleep_score, sleep_category, _ = compute_sleep_score(stage_percentages)

    return {
        "user_id": user_id,
        "sleep_date": sleep_date,
        "source": "seed",
        "metrics": {
            "efficiency": efficiency,
            "latency_minutes": _sleep_onset_latency_minutes(stages),
            "deep_sleep_pct": stage_percentages["N3"],
            "rem_sleep_pct": stage_percentages["REM"],
            "cycles": _count_cycles(stages),
        },
        "stage_percentages": stage_percentages,
        "stage_segments": _segments_from_stages(stages),
        "predicted_classes": stages,
        "epoch_seconds": EPOCH_SECONDS,
        "waso_minutes": _waso_minutes(stages),
        "sleep_score": sleep_score,
        "sleep_category": sleep_category,
        "created_at": utcnow_iso(),
    }


def _build_workout(rng: random.Random, user_id: str, workout_date: str) -> dict:
    activity_type = rng.choice(_ACTIVITIES)
    duration_min = rng.randint(15, 75)
    calories = round(duration_min * rng.uniform(4.0, 12.0))

    # Simulate a plausible raw beat-to-beat interval series around a
    # resting-ish mean IBI with realistic breath-to-breath variability.
    base_ibi = rng.uniform(650, 950)
    raw_ibi_ms = [
        round(base_ibi + rng.gauss(0, base_ibi * 0.06), 1) for _ in range(rng.randint(60, 160))
    ]

    hrv = compute_hrv_metrics(raw_ibi_ms)
    activity_class = classify_activity(duration_min, calories, hrv.get("recovery_score"))

    return {
        "user_id": user_id,
        "workout_date": workout_date,
        "activity_type": activity_type,
        "duration_min": duration_min,
        "calories": calories,
        "raw_ibi_ms": raw_ibi_ms,
        "hrv": hrv,
        "activity_class": activity_class,
        "created_at": utcnow_iso(),
    }


def _build_mood_entry(rng: random.Random, user_id: str, entry_datetime: datetime) -> dict:
    journal_text = rng.choice(_JOURNAL_BANK)
    sentiment = analyze_sentiment(journal_text)
    mood_score = rng.choices([1, 2, 3, 4, 5], weights=[1, 2, 4, 5, 3])[0]

    return {
        "user_id": user_id,
        "mood_score": mood_score,
        "journal_text": journal_text,
        "sentiment_score": sentiment.get("sentiment_score"),
        "created_at": entry_datetime.isoformat(),
    }


def seed_demo_data(
    db,
    user_id: str = DEMO_USER_ID,
    days: int = 14,
    force: bool = False,
    seed: int | None = None,
) -> dict:
    """Insert `days` worth of sample sleep/fitness/mood logs for `user_id`.

    Returns a small summary dict. No-ops (unless force=True) if the user
    already has any sleep sessions, so re-running the app doesn't keep
    duplicating demo data.
    """
    if db is None:
        return {"skipped": "no database configured"}

    if not force and db.sleep_sessions.count_documents({"user_id": user_id}) > 0:
        return {"skipped": "demo data already present"}

    rng = random.Random(seed)
    today = datetime.utcnow().date()

    inserted = {"sleep_sessions": 0, "fitness_workouts": 0, "mood_entries": 0}

    for offset in range(days, 0, -1):
        day = today - timedelta(days=offset)
        day_str = day.isoformat()

        sleep_doc = _build_sleep_session(rng, user_id, day_str)
        db.sleep_sessions.insert_one(sleep_doc)
        inserted["sleep_sessions"] += 1

        if rng.random() < 0.75:
            workout_doc = _build_workout(rng, user_id, day_str)
            db.fitness_workouts.insert_one(workout_doc)
            inserted["fitness_workouts"] += 1

        if rng.random() < 0.9:
            entry_time = datetime.combine(day, datetime.min.time()) + timedelta(
                hours=rng.uniform(18, 23)
            )
            mood_doc = _build_mood_entry(rng, user_id, entry_time)
            db.mood_entries.insert_one(mood_doc)
            inserted["mood_entries"] += 1

    return {"user_id": user_id, "days": days, "inserted": inserted}
