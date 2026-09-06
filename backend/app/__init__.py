from flask import Flask
from flask_cors import CORS
from pymongo import MongoClient

from .db import ensure_collections
from .routes import register_routes


def create_app() -> Flask:
    app = Flask(__name__)
    app.config.from_object("config.Config")

    CORS(app, resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}})

    if app.config.get("MONGO_URI"):
        # Real MongoDB configured (e.g. Atlas or a local mongod) - use it as-is.
        client = MongoClient(app.config["MONGO_URI"])
        app.mongo_client = client
        app.db = client[app.config.get("MONGO_DB_NAME")]
        app.db_mode = "mongodb"
        ensure_collections(app.db)
    else:
        # No MONGO_URI set: fall back to an in-process, in-memory mock of
        # MongoDB (mongomock) so the app - and the dashboard tabs - work
        # out of the box without requiring a real database install. It is
        # seeded with sample data below so there's something to look at on
        # first run; set MONGO_URI to point at a real MongoDB for
        # persistent, multi-user storage instead.
        import mongomock

        from .seed import seed_demo_data

        app.mongo_client = mongomock.MongoClient()
        app.db = app.mongo_client[app.config.get("MONGO_DB_NAME") or "major_project"]
        app.db_mode = "mongomock (in-memory demo database - set MONGO_URI for real storage)"
        ensure_collections(app.db)
        seed_demo_data(app.db)

    register_routes(app)
    return app
