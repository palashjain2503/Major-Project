from flask import Blueprint, current_app, jsonify

core_bp = Blueprint("core", __name__)


@core_bp.get("/api/health")
def health():
    return jsonify(
        status="ok",
        db_connected=current_app.db is not None,
        db_mode=getattr(current_app, "db_mode", "none"),
    )


@core_bp.post("/api/debug/seed-demo")
def seed_demo():
    """Seed demo data into the current DB (useful for in-memory demos).

    This endpoint is intentionally simple and unauthenticated; it's meant
    for local development only. It calls the same seeding function used at
    app startup and returns a small summary of inserted documents.
    """
    try:
        from ..seed import seed_demo_data, DEMO_USER_ID
    except Exception:
        return jsonify(error="seeding not available"), 501

    db = current_app.db
    if db is None:
        return jsonify(error="no database configured"), 503

    result = seed_demo_data(db, user_id=DEMO_USER_ID, days=14, force=True)
    return jsonify(result)


@core_bp.post("/api/debug/clear-all")
def clear_all():
    """Clear demo collections (development only).

    Deletes documents from primary demo collections and returns counts.
    """
    db = current_app.db
    if db is None:
        return jsonify(error="no database configured"), 503
    # Only supported in development/demo environments.
    deleted = {}
    try:
        deleted["sleep_sessions"] = db.sleep_sessions.delete_many({}).deleted_count
        deleted["fitness_workouts"] = db.fitness_workouts.delete_many({}).deleted_count
        deleted["mood_entries"] = db.mood_entries.delete_many({}).deleted_count
    except Exception as exc:
        return jsonify(error=f"failed to clear collections: {exc}"), 500
    return jsonify({"deleted": deleted})


@core_bp.get('/api/debug/model-info')
def model_info():
    """Return information about configured sleep model paths for debugging.

    Shows the configured `SLEEP_MODEL_PATH` (if any) and whether the default
    bundled model file exists on disk. Intended for local development.
    """
    from pathlib import Path

    app = current_app
    env_path = app.config.get('SLEEP_MODEL_PATH') or None
    default_path = None
    try:
        from ..sleep_inference import _default_model_path

        default_path = str(_default_model_path())
    except Exception:
        default_path = None

    def info_for(path):
        if not path:
            return None
        p = Path(path)
        return {
            'path': str(p),
            'exists': p.exists(),
            'size': p.stat().st_size if p.exists() else None,
        }

    return jsonify({'env_model': info_for(env_path), 'default_model': info_for(default_path)})
