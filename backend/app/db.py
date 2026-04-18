from pymongo.errors import OperationFailure

from .schemas import COLLECTION_SCHEMAS


def ensure_collections(db) -> None:
    if db is None:
        return

    existing = set(db.list_collection_names())

    for name, schema in COLLECTION_SCHEMAS.items():
        if name in existing:
            try:
                db.command("collMod", name, validator=schema, validationLevel="moderate")
            except OperationFailure:
                pass
        else:
            db.create_collection(name, validator=schema, validationLevel="moderate")

    db.sleep_sessions.create_index([("user_id", 1), ("sleep_date", -1)])
    db.fitness_workouts.create_index([("user_id", 1), ("workout_date", -1)])
    db.mood_entries.create_index([("user_id", 1), ("created_at", -1)])
