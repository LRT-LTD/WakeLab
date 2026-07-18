#!/usr/bin/env python3
import sqlite3
from datetime import datetime
from pathlib import Path

from wakelab.config.loader import get_data_dir, load_config


def database_path() -> Path:
    """Return the configured runtime event database path."""
    return get_data_dir(load_config()) / "database" / "wakelab.db"


def init_db() -> Path:
    path = database_path()
    path.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                event_type TEXT NOT NULL,
                message TEXT NOT NULL
            )
            """
        )
        conn.commit()

    return path


def log_event(event_type, message):
    path = init_db()
    with sqlite3.connect(path) as conn:
        conn.execute(
            "INSERT INTO events (created_at, event_type, message) VALUES (?, ?, ?)",
            (datetime.now().isoformat(timespec="seconds"), event_type, message),
        )
        conn.commit()


def get_recent_events(limit=25):
    path = init_db()
    with sqlite3.connect(path) as conn:
        rows = conn.execute(
            "SELECT created_at, event_type, message FROM events "
            "ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()

    return [
        {"created_at": row[0], "event_type": row[1], "message": row[2]}
        for row in rows
    ]
