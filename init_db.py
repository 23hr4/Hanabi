"""Rebuild the whole database from scratch:  python init_db.py

1. Deletes everything in the database (all tables and data).
2. Runs every file in sql/schema/ in name order (01_..., 02_..., ...).
3. Fills the tables with sample data (seed/seed.py).
Everyone runs the same files, so everyone gets the same database.
"""
from pathlib import Path

from db import connect
from seed.seed import run as run_seed

ROOT = Path(__file__).parent


def main():
    conn = connect()
    try:
        with conn, conn.cursor() as cur:  # one transaction: all or nothing
            cur.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")
            for f in sorted((ROOT / "sql" / "schema").glob("*.sql")):
                print("schema:", f.name)
                cur.execute(f.read_text(encoding="utf-8"))
            run_seed(cur)
        print("Done. Run: flask run")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
