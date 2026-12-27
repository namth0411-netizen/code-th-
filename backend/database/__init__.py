import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).parent


@contextmanager
def connection():
    db = sqlite3.connect(os.getenv("MOVIE_DB", ROOT / "db.sqlite3"))
    try:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        with db:
            yield db
    finally:
        db.close()


def init_db():
    with connection() as db:
        db.executescript((ROOT / "schema.sql").read_text(encoding="utf8"))
