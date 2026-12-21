import sqlite3
from pathlib import Path

type Scope = tuple[str, str]


def connect(path: str | Path) -> sqlite3.Connection:
    db = sqlite3.connect(path, timeout=5)
    db.row_factory = sqlite3.Row
    db.executescript("""
        CREATE TABLE IF NOT EXISTS todos(
            id INTEGER PRIMARY KEY, user TEXT, session TEXT, text TEXT, done INTEGER DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS receipts(
            user TEXT, session TEXT, call_id TEXT, result TEXT,
            PRIMARY KEY(user, session, call_id)
        );
    """)
    return db
