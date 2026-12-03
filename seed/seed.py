"""Fills all tables with sample data, in foreign-key order.

Each member writes their own seed file in this folder with functions that take a
cursor, e.g.  def seed_users(cur): cur.execute("INSERT ...", (...))
then un-comments their line(s) in STEPS below.

The random seed is fixed, so Faker and random produce the SAME data on every
computer: user 5 is the same person for everyone.
"""
import importlib
import random

from faker import Faker

# (file in seed/, function name)  – order matters: a table's parents come first.
STEPS = [
    ("users_seed", "seed_users"),                       # Şevval
    ("catalog_seed", "seed_catalog"),                    # Zehra (categories, games, game_categories)
    ("catalog_seed", "seed_owned_games"),                # Zehra (needs users)
    ("nights_seed", "seed_nights"),                     # Sudenaz
    ("participation_seed", "seed_participants"),        # Mahmut (night_participants, co_hosts)
    ("nights_seed", "seed_sessions"),                   # Sudenaz (needs co_hosts)
    # ("participation_seed", "seed_seats"),               # Mahmut
    # ("results_seed", "seed_results"),                   # Zeynep
    ("host_ratings_seed", "seed_host_ratings"),                # Şevval
    # ("results_seed", "seed_reports"),                   # Zeynep
    ("participation_seed", "seed_seats"),               # Mahmut
    ("results_seed", "seed_results"),                   # Zeynep
    ("results_seed", "seed_reports"),                   # Zeynep
]


def run(cur):
    random.seed(302)
    Faker.seed(302)
    for module, func in STEPS:
        print(f"seed: {module}.{func}")
        getattr(importlib.import_module(f"seed.{module}"), func)(cur)
