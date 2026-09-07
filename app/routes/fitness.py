from __future__ import annotations

from flask import Blueprint, current_app, jsonify, request
from bson import ObjectId

from ..hrv import classify_activity, compute_hrv_metrics
from ..utils import parse_limit, require_db, serialize_doc, utcnow_iso

fitness_bp = Blueprint("fitness", __name__)


@fitness_bp.post("/api/fitness/workouts")
def create_workout():
    app = current_app
    db_error = require_db(app)
    if db_error:
        return db_error
    payload = request.get_json(silent=True) or {}
    if not payload.get("user_id") or not payload.get("workout_date"):
        return jsonify(error="user_id and workout_date are required"), 400

    raw_ibi_ms = payload.get("raw_ibi_ms")
    hrv_payload = payload.get("hrv") or {}
    if raw_ibi_ms:
        computed = compute_hrv_metrics(raw_ibi_ms)
        # Only fill in values the caller didn't already supply explicitly.
        for key in ("rmssd", "sdnn", "recovery_score"):
            hrv_payload.setdefault(key, computed.get(key))
        payload["hrv"] = hrv_payload
    elif hrv_payload:
        payload["hrv"] = hrv_payload

    if not payload.get("activity_class"):
        classified = classify_activity(
            payload.get("duration_min"),
            payload.get("calories"),
            recovery_score=(payload.get("hrv") or {}).get("recovery_score"),
        )
        if classified:
            payload["activity_class"] = classified

    payload.setdefault("created_at", utcnow_iso())
    result = app.db.fitness_workouts.insert_one(payload)
    doc = app.db.fitness_workouts.find_one({"_id": result.inserted_id})
    return jsonify(serialize_doc(doc)), 201


@fitness_bp.get("/api/fitness/workouts")
def list_workouts():
    app = current_app
    db_error = require_db(app)
    if db_error:
        return db_error
    user_id = request.args.get("user_id")
    limit = parse_limit(request.args.get("limit"))
    skip = int(request.args.get("skip", 0))
    query = {"user_id": user_id} if user_id else {}
    cursor = (
        app.db.fitness_workouts.find(query)
        .sort("workout_date", -1)
        .skip(skip)
        .limit(limit)
    )
    return jsonify([serialize_doc(doc) for doc in cursor])


@fitness_bp.get("/api/fitness/workouts/<workout_id>")
def get_workout(workout_id):
    app = current_app
    db_error = require_db(app)
    if db_error:
        return db_error
    try:
        doc = app.db.fitness_workouts.find_one({"_id": ObjectId(workout_id)})
    except Exception:
        return jsonify(error="invalid workout id"), 400
    if not doc:
        return jsonify(error="not found"), 404
    return jsonify(serialize_doc(doc))


@fitness_bp.post("/api/fitness/hrv/preview")
def preview_hrv():
    """Compute HRV metrics + intensity label without saving anything.

    Lets the frontend show a live preview while a workout is being
    logged, before the user submits the form.
    """
    payload = request.get_json(silent=True) or {}
    raw_ibi_ms = payload.get("raw_ibi_ms")
    if not raw_ibi_ms:
        return jsonify(error="raw_ibi_ms is required"), 400

    metrics = compute_hrv_metrics(raw_ibi_ms)
    activity_class = classify_activity(
        payload.get("duration_min"),
        payload.get("calories"),
        recovery_score=metrics.get("recovery_score"),
    )
    return jsonify({**metrics, "activity_class": activity_class})
