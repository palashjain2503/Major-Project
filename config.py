import os


class Config:
    MONGO_URI = os.getenv("MONGO_URI", "")
    MONGO_DB_NAME = os.getenv("MONGO_DB_NAME", "major_project")
    CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:5173")
    SLEEP_MODEL_PATH = os.getenv("SLEEP_MODEL_PATH", "")
