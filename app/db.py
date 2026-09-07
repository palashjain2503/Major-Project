from .schemas import COLLECTION_SCHEMAS


def ensure_collections(db) -> None:
    """Create collections (with schema validators) and indexes.

    Wrapped defensively: this also runs against the lightweight in-memory
    mongomock database used when no MONGO_URI is configured, which doesn't
    support every real-MongoDB admin command (validators, collMod). Any
    failure here is non-fatal - worst case the collection is just created
    lazily on first insert, without server-side schema validation.
    """
    if db is None:
        return

    try:
        existing = set(db.list_collection_names())
    except Exception:
        existing = set()

    for name, schema in COLLECTION_SCHEMAS.items():
        try:
            if name in existing:
                db.command("collMod", name, validator=schema, validationLevel="moderate")
            else:
                db.create_collection(name, validator=schema, validationLevel="moderate")
        except Exception:
            pass

    try:
        db.sleep_sessions.create_index([("user_id", 1), ("sleep_date", -1)])
        db.fitness_workouts.create_index([("user_id", 1), ("workout_date", -1)])
        db.mood_entries.create_index([("user_id", 1), ("created_at", -1)])
    except Exception:
        pass
