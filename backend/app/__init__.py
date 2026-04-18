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
        client = MongoClient(app.config["MONGO_URI"])
        app.mongo_client = client
        app.db = client[app.config.get("MONGO_DB_NAME")]
        ensure_collections(app.db)
    else:
        app.mongo_client = None
        app.db = None

    register_routes(app)
    return app
