from __future__ import annotations

import math
from datetime import datetime
from typing import Any, Iterable

from flask import jsonify


def require_db(app):
    """Return a Flask error response if MongoDB is not configured, else None."""
    if app.db is None:
        return jsonify(error="MongoDB is not configured"), 503
    return None


def serialize_doc(doc: dict | None) -> dict | None:
    """Convert a MongoDB document's ObjectId into a plain string `id` field."""
    if not doc:
        return doc
    if "_id" in doc:
        doc["id"] = str(doc.pop("_id"))
    elif "id" not in doc:
        doc["id"] = None
    return doc


def parse_iso_date(value: str):
    try:
        return datetime.fromisoformat(value).date()
    except (TypeError, ValueError):
        return None


def parse_limit(value, default: int = 50, max_value: int = 200) -> int:
    try:
        limit = int(value)
    except (TypeError, ValueError):
        return default
    return max(1, min(limit, max_value))


def pearson(points: Iterable[tuple[float, float]]) -> float | None:
    points = list(points)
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


def utcnow_iso() -> str:
    return datetime.utcnow().isoformat()
