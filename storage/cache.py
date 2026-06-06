import sqlite3
import json
import time
from typing import Optional


def init_cache(conn: sqlite3.Connection) -> None:
    c = conn.cursor()
    c.execute("""
    CREATE TABLE IF NOT EXISTS cache (
        cache_key TEXT PRIMARY KEY,
        created_at INTEGER,
        response_json TEXT
    )
    """)
    conn.commit()


def get_cached_response(conn: sqlite3.Connection, cache_key: str) -> Optional[dict]:
    c = conn.cursor()
    c.execute("SELECT response_json FROM cache WHERE cache_key = ?", (cache_key,))
    row = c.fetchone()
    if not row:
        return None
    try:
        return json.loads(row[0])
    except Exception:
        return None


def set_cached_response(conn: sqlite3.Connection, cache_key: str, response: dict) -> None:
    c = conn.cursor()
    c.execute("INSERT OR REPLACE INTO cache (cache_key, created_at, response_json) VALUES (?, ?, ?)", (cache_key, int(time.time()), json.dumps(response)))
    conn.commit()
