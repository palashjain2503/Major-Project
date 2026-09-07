from pathlib import Path

from flask import Flask
from flask_cors import CORS
from pymongo import MongoClient

from .db import ensure_collections
from .local_db import LocalMongoClient
from .routes import register_routes


def create_app() -> Flask:
    app = Flask(__name__)
    app.config.from_object("config.Config")

    CORS(app, resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}})

    if app.config.get("MONGO_URI"):
        client = MongoClient(app.config["MONGO_URI"])
        app.mongo_client = client
        app.db = client[app.config.get("MONGO_DB_NAME")]
        app.db_mode = "mongodb"
        ensure_collections(app.db)
    else:
        db_dir = Path(__file__).resolve().parents[1] / "data"
        db_dir.mkdir(parents=True, exist_ok=True)
        db_path = db_dir / "local_db.json"

        app.mongo_client = LocalMongoClient(db_path)
        app.db = app.mongo_client[app.config.get("MONGO_DB_NAME") or "major_project"]
        app.db_mode = "local-json (persisted demo database)"
        ensure_collections(app.db)

        from .seed import seed_demo_data

        seed_demo_data(app.db)

    register_routes(app)
    return app
