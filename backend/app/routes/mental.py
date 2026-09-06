from __future__ import annotations

from flask import Blueprint, current_app, jsonify, request
from bson import ObjectId

from ..sentiment import analyze_sentiment
from ..utils import parse_limit, require_db, serialize_doc, utcnow_iso

mental_bp = Blueprint("mental", __name__)


@mental_bp.post("/api/mental/moods")
def create_mood_entry():
    app = current_app
    db_error = require_db(app)
    if db_error:
        return db_error
    payload = request.get_json(silent=True) or {}
    if not payload.get("user_id") or payload.get("mood_score") is None:
        return jsonify(error="user_id and mood_score are required"), 400

    if payload.get("sentiment_score") is None and payload.get("journal_text"):
        sentiment = analyze_sentiment(payload.get("journal_text"))
        if sentiment.get("sentiment_score") is not None:
            payload["sentiment_score"] = sentiment["sentiment_score"]

    payload.setdefault("created_at", utcnow_iso())
    result = app.db.mood_entries.insert_one(payload)
    doc = app.db.mood_entries.find_one({"_id": result.inserted_id})
    return jsonify(serialize_doc(doc)), 201


@mental_bp.get("/api/mental/moods")
def list_mood_entries():
    app = current_app
    db_error = require_db(app)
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


@mental_bp.get("/api/mental/moods/<entry_id>")
def get_mood_entry(entry_id):
    app = current_app
    db_error = require_db(app)
    if db_error:
        return db_error
    try:
        doc = app.db.mood_entries.find_one({"_id": ObjectId(entry_id)})
    except Exception:
        return jsonify(error="invalid mood id"), 400
    if not doc:
        return jsonify(error="not found"), 404
    return jsonify(serialize_doc(doc))


@mental_bp.post("/api/mental/sentiment/preview")
def preview_sentiment():
    """Score journal text without saving - lets the UI show sentiment live."""
    payload = request.get_json(silent=True) or {}
    text = payload.get("journal_text") or payload.get("text")
    if not text:
        return jsonify(error="journal_text is required"), 400
    return jsonify(analyze_sentiment(text))
