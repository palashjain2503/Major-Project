from __future__ import annotations

from flask import Blueprint, current_app, jsonify, request

from ..utils import parse_iso_date, pearson, require_db

insights_bp = Blueprint("insights", __name__)


@insights_bp.get("/api/insights/correlation")
def correlation_insight():
    app = current_app
    db_error = require_db(app)
    if db_error:
        return db_error
    user_id = request.args.get("user_id")
    if not user_id:
        return jsonify(error="user_id is required"), 400
    sleep_docs = app.db.sleep_sessions.find({"user_id": user_id})
    fitness_docs = app.db.fitness_workouts.find({"user_id": user_id})

    sleep_by_date = {}
    for doc in sleep_docs:
        sleep_date = parse_iso_date(doc.get("sleep_date"))
        if sleep_date and doc.get("metrics", {}).get("deep_sleep_pct") is not None:
            sleep_by_date[sleep_date] = doc["metrics"]["deep_sleep_pct"]

    fitness_by_date = {}
    for doc in fitness_docs:
        workout_date = parse_iso_date(doc.get("workout_date"))
        if workout_date and doc.get("hrv", {}).get("recovery_score") is not None:
            fitness_by_date[workout_date] = doc["hrv"]["recovery_score"]

    points = []
    for date_key, deep_sleep_pct in sleep_by_date.items():
        if date_key in fitness_by_date:
            points.append((deep_sleep_pct, fitness_by_date[date_key], date_key.isoformat()))

    corr_value = pearson([(p[0], p[1]) for p in points])
    payload = [
        {"date": p[2], "deep_sleep_pct": p[0], "recovery_score": p[1]} for p in points
    ]

    explanation = _correlation_explanation(corr_value, len(payload))

    return jsonify({"correlation": corr_value, "points": payload, "explanation": explanation})


def _correlation_explanation(corr_value: float | None, sample_size: int) -> str:
    if sample_size < 3:
        return "Not enough overlapping sleep and workout days yet to estimate a correlation."
    if corr_value is None:
        return "Correlation could not be computed from the available data."

    strength = abs(corr_value)
    if strength < 0.2:
        strength_label = "little to no"
    elif strength < 0.4:
        strength_label = "a weak"
    elif strength < 0.6:
        strength_label = "a moderate"
    elif strength < 0.8:
        strength_label = "a strong"
    else:
        strength_label = "a very strong"

    direction = "positive" if corr_value >= 0 else "negative"
    return (
        f"There is {strength_label} {direction} relationship (r={corr_value:.2f}) between "
        f"deep-sleep percentage and next-day HRV recovery score, based on {sample_size} "
        "overlapping day(s)."
    )


@insights_bp.get("/api/insights/stress-signal")
def stress_signal():
    app = current_app
    db_error = require_db(app)
    if db_error:
        return db_error
    user_id = request.args.get("user_id")
    if not user_id:
        return jsonify(error="user_id is required"), 400
    days = int(request.args.get("days", 7))

    sleep_docs = list(app.db.sleep_sessions.find({"user_id": user_id}))
    fitness_docs = list(app.db.fitness_workouts.find({"user_id": user_id}))
    mood_docs = list(app.db.mood_entries.find({"user_id": user_id}))

    sleep_map = {}
    for doc in sleep_docs:
        date_key = parse_iso_date(doc.get("sleep_date"))
        if date_key:
            sleep_map[date_key] = doc.get("metrics", {})

    fitness_map = {}
    for doc in fitness_docs:
        date_key = parse_iso_date(doc.get("workout_date"))
        if date_key:
            fitness_map[date_key] = doc.get("hrv", {})

    mood_map = {}
    for doc in mood_docs:
        date_key = parse_iso_date(doc.get("created_at"))
        if date_key:
            mood_map[date_key] = doc

    all_dates = sorted(set(sleep_map) | set(fitness_map) | set(mood_map), reverse=True)
    window_dates = all_dates[:days]

    low_eff = 0
    low_recovery = 0
    low_mood = 0
    combined = 0
    for date_key in window_dates:
        efficiency = sleep_map.get(date_key, {}).get("efficiency")
        recovery = fitness_map.get(date_key, {}).get("recovery_score")
        mood_score = mood_map.get(date_key, {}).get("mood_score")

        eff_flag = efficiency is not None and efficiency < 85
        rec_flag = recovery is not None and recovery < 50
        mood_flag = mood_score is not None and mood_score < 3

        low_eff += int(eff_flag)
        low_recovery += int(rec_flag)
        low_mood += int(mood_flag)
        if eff_flag and rec_flag and mood_flag:
            combined += 1

    signal = "high" if combined >= 3 else "normal"
    explanation = _stress_signal_explanation(
        signal, len(window_dates), low_eff, low_recovery, low_mood, combined
    )

    return jsonify(
        {
            "window_days": len(window_dates),
            "low_efficiency_days": low_eff,
            "low_recovery_days": low_recovery,
            "low_mood_days": low_mood,
            "combined_days": combined,
            "signal": signal,
            "explanation": explanation,
        }
    )


def _stress_signal_explanation(
    signal: str,
    window_days: int,
    low_eff: int,
    low_recovery: int,
    low_mood: int,
    combined: int,
) -> str:
    if window_days == 0:
        return "No logged sleep, workout, or mood data yet in this window."
    if signal == "high":
        return (
            f"{combined} of the last {window_days} day(s) had low sleep efficiency, low HRV "
            "recovery, and low mood together - a pattern consistent with elevated stress. "
            "Consider prioritizing recovery (earlier bedtime, lighter training, or a rest day)."
        )
    return (
        f"No sustained overlap of low sleep efficiency, low HRV recovery, and low mood in the "
        f"last {window_days} day(s) (low efficiency: {low_eff}, low recovery: {low_recovery}, "
        f"low mood: {low_mood}). Signal is normal."
    )
