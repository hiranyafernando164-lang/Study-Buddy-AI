import os, sqlite3
from pathlib import Path

DB_PATH = os.environ.get("STUDYBUDDY_DB", str(Path(__file__).resolve().parent.parent / "studybuddy.db"))


def connect(path: str | None = None) -> sqlite3.Connection:
    conn = sqlite3.connect(path or DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(path: str | None = None) -> None:
    conn = connect(path)
    conn.executescript(Path(__file__).with_name("schema.sql").read_text())
    # Databases created by v1 have no session notes column.
    if "note" not in {r["name"] for r in conn.execute("PRAGMA table_info(sessions)")}:
        conn.execute("ALTER TABLE sessions ADD COLUMN note TEXT")
    conn.commit()
    conn.close()


def get_conn():
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()
