COLLECTION_SCHEMAS = {
    "sleep_sessions": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["user_id", "sleep_date", "metrics", "created_at"],
            "properties": {
                "user_id": {"bsonType": "string"},
                "sleep_date": {"bsonType": "string"},
                "source": {"bsonType": "string"},
                "edf_filename": {"bsonType": "string"},
                "notes": {"bsonType": "string"},
                "metrics": {
                    "bsonType": "object",
                    "required": ["efficiency", "latency_minutes"],
                    "properties": {
                        "efficiency": {"bsonType": "number"},
                        "latency_minutes": {"bsonType": "number"},
                        "deep_sleep_pct": {"bsonType": "number"},
                        "rem_sleep_pct": {"bsonType": "number"},
                        "cycles": {"bsonType": "int"}
                    }
                },
                "stage_segments": {
                    "bsonType": "array",
                    "items": {
                        "bsonType": "object",
                        "required": ["start_sec", "end_sec", "stage"],
                        "properties": {
                            "start_sec": {"bsonType": "number"},
                            "end_sec": {"bsonType": "number"},
                            "stage": {"bsonType": "string"}
                        }
                    }
                },
                "created_at": {"bsonType": "string"}
            }
        }
    },
    "fitness_workouts": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["user_id", "workout_date", "created_at"],
            "properties": {
                "user_id": {"bsonType": "string"},
                "workout_date": {"bsonType": "string"},
                "activity_type": {"bsonType": "string"},
                "duration_min": {"bsonType": "number"},
                "calories": {"bsonType": "number"},
                "hrv": {
                    "bsonType": "object",
                    "properties": {
                        "rmssd": {"bsonType": "number"},
                        "sdnn": {"bsonType": "number"},
                        "recovery_score": {"bsonType": "number"}
                    }
                },
                "raw_ibi_ms": {
                    "bsonType": "array",
                    "items": {"bsonType": "number"}
                },
                "activity_class": {"bsonType": "string"},
                "created_at": {"bsonType": "string"}
            }
        }
    },
    "mood_entries": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["user_id", "mood_score", "created_at"],
            "properties": {
                "user_id": {"bsonType": "string"},
                "mood_score": {"bsonType": "int", "minimum": 1, "maximum": 5},
                "journal_text": {"bsonType": "string"},
                "sentiment_score": {"bsonType": "number"},
                "created_at": {"bsonType": "string"}
            }
        }
    }
}
