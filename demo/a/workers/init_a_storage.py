"""Add Functionality A's local tables to an existing BRFN SQLite v2 database."""

import argparse
import sqlite3
from contextlib import closing
from pathlib import Path

DATABASE = Path(__file__).resolve().parents[2] / "database"
APPLICATION_ID = 1112688206
SHARED_VERSION = 2


def initialise(path):
    with closing(sqlite3.connect(Path(path).resolve().as_uri() + "?mode=rw", uri=True)) as db:
        db.execute("PRAGMA foreign_keys = ON")
        if (db.execute("PRAGMA application_id").fetchone()[0] != APPLICATION_ID
            or db.execute("PRAGMA user_version").fetchone()[0] != SHARED_VERSION):
            raise ValueError("Initialise the shared BRFN SQLite v2 catalog before adding A's tables.")
        db.executescript((DATABASE / "a-schema.sql").read_text(encoding="utf-8"))
        db.executescript((DATABASE / "a-seed.sql").read_text(encoding="utf-8"))
        if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok" or db.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("The shared SQLite database failed its integrity checks.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database")
    args = parser.parse_args()
    initialise(args.database)
    print("Functionality A storage is ready.")
