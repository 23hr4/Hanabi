"""Database access: one psycopg2 connection per request, raw SQL only (no ORM)."""
import os

import psycopg2
import psycopg2.extras
from dotenv import load_dotenv
from flask import g

load_dotenv()  # reads DB_* values from the .env file


def connect():
    """Open a new connection using the settings in .env."""
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5432"),
        dbname=os.getenv("DB_NAME", "hanabi"),
        user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD", ""),
        cursor_factory=psycopg2.extras.RealDictCursor,  # rows come back as dicts: row["name"]
        options="-c timezone=Europe/Istanbul",  # CURRENT_TIMESTAMP in Turkish time, like the app
    )


def get_db():
    """The connection for the current request (opened on first use)."""
    if "db" not in g:
        g.db = connect()
    return g.db


def close_db(exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def query(sql, params=(), one=False):
    """Run a SELECT. Returns a list of dict rows, or one row (or None) if one=True.

    Always pass user values through params, never with f-strings:
        query("SELECT * FROM games WHERE game_id = %s", (game_id,), one=True)
    """
    with get_db().cursor() as cur:
        cur.execute(sql, params)
        rows = cur.fetchall()
    if one:
        return rows[0] if rows else None
    return rows


def execute(sql, params=()):
    """Run one INSERT / UPDATE / DELETE and commit it.

    Returns the first row if the statement has RETURNING, else None.
    On any error the change is rolled back and the error is raised again.
    For several statements that must succeed together, see README (transactions).
    """
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            row = cur.fetchone() if cur.description else None
        conn.commit()
        return row
    except Exception:
        conn.rollback()
        raise
