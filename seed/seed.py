"""Fills all tables with sample data, in foreign-key order.

Each member writes their own seed file in this folder with functions that take a
cursor, e.g.  def seed_users(cur): cur.execute("INSERT ...", (...))
then un-comments their line(s) in STEPS below.

The random seed is fixed, so Faker and random produce the SAME data on every
computer: user 5 is the same person for everyone.
"""
import importlib
import random
from datetime import date

from faker import Faker

# (file in seed/, function name)  – order matters: a table's parents come first.
STEPS = [
    ("users_seed", "seed_users"),                       # Şevval
    ("catalog_seed", "seed_catalog"),                    # Zehra (categories, games, game_categories)
    ("catalog_seed", "seed_owned_games"),                # Zehra (needs users)
    ("nights_seed", "seed_nights"),                     # Sudenaz
    ("participation_seed", "seed_participants"),        # Mahmut (night_participants, co_hosts)
    ("nights_seed", "seed_sessions"),                   # Sudenaz (needs co_hosts)
    ("participation_seed", "seed_seats"),               # Mahmut
    ("nights_seed", "close_past_sessions"),             # Sudenaz (needs seats)
    ("results_seed", "seed_results"),                   # Zeynep
    ("results_seed", "seed_reports"),                   # Zeynep
    ("host_ratings_seed", "seed_host_ratings"),         # Şevval
]


def run(cur):
    random.seed(302)
    Faker.seed(302)
    for module, func in STEPS:
        print(f"seed: {module}.{func}")
        getattr(importlib.import_module(f"seed.{module}"), func)(cur)
    shift_dates(cur)


def shift_dates(cur):
    """The data is generated for the fixed day nights_seed.TODAY. Move every DATE and
    TIMESTAMP value by whole days to today, so the rows stay identical and only the dates
    move. Values written as CURRENT_TIMESTAMP during the seed (e.g. games.created_at)
    are already "now" and stay. One UPDATE per table keeps CHECKs like ends_at > starts_at
    true; user triggers are off meanwhile (the results guard would block finalized rows)."""
    from seed.nights_seed import TODAY
    days = (date.today() - TODAY.date()).days
    if days == 0:
        return
    cur.execute("""SELECT table_name, column_name
                   FROM information_schema.columns
                   WHERE table_schema = 'public'
                     AND data_type IN ('date', 'timestamp without time zone')
                     AND table_name IN (SELECT table_name FROM information_schema.tables
                                        WHERE table_schema = 'public' AND table_type = 'BASE TABLE')
                   ORDER BY table_name, ordinal_position""")
    columns = {}
    for row in cur.fetchall():
        columns.setdefault(row["table_name"], []).append(row["column_name"])
    for table, cols in columns.items():
        sets = ", ".join(f"{c} = CASE WHEN {c} = LOCALTIMESTAMP THEN {c} ELSE {c} + %(days)s * INTERVAL '1 day' END"
                         for c in cols)
        cur.execute(f"ALTER TABLE {table} DISABLE TRIGGER USER")
        cur.execute(f"UPDATE {table} SET {sets}", {"days": days})
        cur.execute(f"ALTER TABLE {table} ENABLE TRIGGER USER")
    print(f"seed: dates moved {days:+d} days (generated for {TODAY:%Y-%m-%d})")
