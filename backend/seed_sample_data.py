"""Populate the database with sample sleep/fitness/mood logs for demos.

When no MONGO_URI is set, the app already auto-seeds an in-memory
database on startup - you don't need this script for that case.

Use this script when MONGO_URI points at a real MongoDB (local or
Atlas) and you want the same kind of sample data there, e.g. to
prepare a persistent demo environment:

    cd backend
    python seed_sample_data.py                # seed demo-user-001, 14 days
    python seed_sample_data.py --user-id me --days 30
    python seed_sample_data.py --force         # re-seed even if data exists
"""

from __future__ import annotations

import argparse

from dotenv import load_dotenv

from app import create_app
from app.seed import DEMO_USER_ID, seed_demo_data


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--user-id", default=DEMO_USER_ID, help="user_id to seed data for")
    parser.add_argument("--days", type=int, default=14, help="number of days of history")
    parser.add_argument("--force", action="store_true", help="seed even if data already exists")
    args = parser.parse_args()

    load_dotenv()
    app = create_app()

    with app.app_context():
        if app.db is None:
            raise SystemExit("No database configured (MONGO_URI is empty).")
        result = seed_demo_data(app.db, user_id=args.user_id, days=args.days, force=args.force)
        print(result)


if __name__ == "__main__":
    main()
