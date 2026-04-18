import math
from datetime import datetime

from bson import ObjectId
from flask import Blueprint, jsonify, request


def register_routes(app) -> None:
    api = Blueprint("api", __name__)

    def require_db():
        if app.db is None:
            return jsonify(error="MongoDB is not configured"), 503
        return None

    def serialize_doc(doc):
        if not doc:
            return doc
        doc["id"] = str(doc.pop("_id"))
        return doc

    def parse_iso_date(value: str):
        try:
            return datetime.fromisoformat(value).date()
        except (TypeError, ValueError):
            return None

    def parse_limit(value, default=50, max_value=200):
        try:
            limit = int(value)
        except (TypeError, ValueError):
            return default
        return max(1, min(limit, max_value))

    def pearson(points):
        if len(points) < 2:
            return None
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        mean_x = sum(xs) / len(xs)
        mean_y = sum(ys) / len(ys)
        num = sum((x - mean_x) * (y - mean_y) for x, y in points)
        den_x = math.sqrt(sum((x - mean_x) ** 2 for x in xs))
        den_y = math.sqrt(sum((y - mean_y) ** 2 for y in ys))
        if den_x == 0 or den_y == 0:
            return None
        return num / (den_x * den_y)

    @api.get("/api/health")
    def health():
        return jsonify(status="ok")

    @api.post("/api/sleep/sessions")
    def create_sleep_session():
        db_error = require_db()
        if db_error:
            return db_error
        payload = request.get_json(silent=True) or {}
        if not payload.get("user_id") or not payload.get("sleep_date"):
            return jsonify(error="user_id and sleep_date are required"), 400
        payload.setdefault("created_at", datetime.utcnow().isoformat())
        result = app.db.sleep_sessions.insert_one(payload)
        doc = app.db.sleep_sessions.find_one({"_id": result.inserted_id})
        return jsonify(serialize_doc(doc)), 201

    @api.get("/api/sleep/sessions")
    def list_sleep_sessions():
        db_error = require_db()
        if db_error:
            return db_error
        user_id = request.args.get("user_id")
        limit = parse_limit(request.args.get("limit"))
        skip = int(request.args.get("skip", 0))
        query = {"user_id": user_id} if user_id else {}
        cursor = (
            app.db.sleep_sessions.find(query).sort("sleep_date", -1).skip(skip).limit(limit)
        )
        return jsonify([serialize_doc(doc) for doc in cursor])

    @api.get("/api/sleep/sessions/<session_id>")
    def get_sleep_session(session_id):
        db_error = require_db()
        if db_error:
            return db_error
        try:
            doc = app.db.sleep_sessions.find_one({"_id": ObjectId(session_id)})
        except Exception:
            return jsonify(error="invalid session id"), 400
        if not doc:
            return jsonify(error="not found"), 404
        return jsonify(serialize_doc(doc))

    @api.post("/api/fitness/workouts")
    def create_workout():
        db_error = require_db()
        if db_error:
            return db_error
        payload = request.get_json(silent=True) or {}
        if not payload.get("user_id") or not payload.get("workout_date"):
            return jsonify(error="user_id and workout_date are required"), 400
        payload.setdefault("created_at", datetime.utcnow().isoformat())
        result = app.db.fitness_workouts.insert_one(payload)
        doc = app.db.fitness_workouts.find_one({"_id": result.inserted_id})
        return jsonify(serialize_doc(doc)), 201

    @api.get("/api/fitness/workouts")
    def list_workouts():
        db_error = require_db()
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

    @api.get("/api/fitness/workouts/<workout_id>")
    def get_workout(workout_id):
        db_error = require_db()
        if db_error:
            return db_error
        try:
            doc = app.db.fitness_workouts.find_one({"_id": ObjectId(workout_id)})
        except Exception:
            return jsonify(error="invalid workout id"), 400
        if not doc:
            return jsonify(error="not found"), 404
        return jsonify(serialize_doc(doc))

    @api.post("/api/mental/moods")
    def create_mood_entry():
        db_error = require_db()
        if db_error:
            return db_error
        payload = request.get_json(silent=True) or {}
        if not payload.get("user_id") or payload.get("mood_score") is None:
            return jsonify(error="user_id and mood_score are required"), 400
        payload.setdefault("created_at", datetime.utcnow().isoformat())
        result = app.db.mood_entries.insert_one(payload)
        doc = app.db.mood_entries.find_one({"_id": result.inserted_id})
        return jsonify(serialize_doc(doc)), 201

    @api.get("/api/mental/moods")
    def list_mood_entries():
        db_error = require_db()
        if db_error:
            return db_error
        user_id = request.args.get("user_id")
        limit = parse_limit(request.args.get("limit"))
        skip = int(request.args.get("skip", 0))
        query = {"user_id": user_id} if user_id else {}
        cursor = (
            app.db.mood_entries.find(query).sort("created_at", -1).skip(skip).limit(limit)
        )
        return jsonify([serialize_doc(doc) for doc in cursor])

    @api.get("/api/mental/moods/<entry_id>")
    def get_mood_entry(entry_id):
        db_error = require_db()
        if db_error:
            return db_error
        try:
            doc = app.db.mood_entries.find_one({"_id": ObjectId(entry_id)})
        except Exception:
            return jsonify(error="invalid mood id"), 400
        if not doc:
            return jsonify(error="not found"), 404
        return jsonify(serialize_doc(doc))

    @api.get("/api/insights/correlation")
    def correlation_insight():
        db_error = require_db()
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
        return jsonify({"correlation": corr_value, "points": payload})

    @api.get("/api/insights/stress-signal")
    def stress_signal():
        db_error = require_db()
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

        return jsonify(
            {
                "window_days": len(window_dates),
                "low_efficiency_days": low_eff,
                "low_recovery_days": low_recovery,
                "low_mood_days": low_mood,
                "combined_days": combined,
                "signal": "high" if combined >= 3 else "normal",
            }
        )

    app.register_blueprint(api)
