import sqlite3
import json
from typing import Optional


def init(db_path: str = "forms.db") -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    c = conn.cursor()
    c.execute("""
    CREATE TABLE IF NOT EXISTS forms (
        id INTEGER PRIMARY KEY,
        url TEXT UNIQUE,
        title TEXT,
        data TEXT
    )
    """)
    c.execute("""
    CREATE TABLE IF NOT EXISTS responses (
        id INTEGER PRIMARY KEY,
        form_url TEXT,
        answers TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)
    conn.commit()
    return conn


def save_form(conn: sqlite3.Connection, form) -> None:
    c = conn.cursor()
    c.execute("INSERT OR REPLACE INTO forms (url, title, data) VALUES (?, ?, ?)", (form.url, form.title, json.dumps(form.model_dump())))
    conn.commit()


def save_response(conn: sqlite3.Connection, form_url: str, answers: dict) -> None:
    c = conn.cursor()
    c.execute("INSERT INTO responses (form_url, answers) VALUES (?, ?)", (form_url, json.dumps(answers)))
    conn.commit()
