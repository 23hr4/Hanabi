"""Sample data for categories, games, game_categories and owned_games. Owner: Zehra Erdem.

ponytail: ~20 hand-written games so the site works today; replaced by the
Kaggle BoardGameGeek import (data/) later. Numbers are typical box values.
"""
import random
from datetime import datetime, timedelta

CATEGORIES = ["Strategy", "Family", "Party", "Thematic", "Abstract", "Wargames", "Children's", "Customizable"]

# name, year, min players, max players, play time (min), min age, categories
GAMES = [
    ("Catan", 1995, 3, 4, 120, 10, ["Strategy", "Family"]),
    ("Carcassonne", 2000, 2, 5, 45, 7, ["Family"]),
    ("Ticket to Ride", 2004, 2, 5, 60, 8, ["Family"]),
    ("Pandemic", 2008, 2, 4, 45, 8, ["Strategy", "Thematic"]),
    ("Azul", 2017, 2, 4, 45, 8, ["Abstract", "Family"]),
    ("Codenames", 2015, 2, 8, 15, 14, ["Party"]),
    ("7 Wonders", 2010, 2, 7, 30, 10, ["Strategy", "Family"]),
    ("Splendor", 2014, 2, 4, 30, 10, ["Strategy", "Family"]),
    ("Dixit", 2008, 3, 6, 30, 8, ["Party", "Family"]),
    ("Hanabi", 2010, 2, 5, 25, 8, ["Party", "Family"]),
    ("Monopoly", 1935, 2, 8, 180, 8, ["Family"]),
    ("UNO", 1971, 2, 10, 15, 6, ["Party", "Family"]),
    ("Wingspan", 2019, 1, 5, 70, 10, ["Strategy"]),
    ("Terraforming Mars", 2016, 1, 5, 120, 12, ["Strategy"]),
    ("Kingdomino", 2016, 2, 4, 15, 8, ["Family"]),
    ("Love Letter", 2012, 2, 4, 20, 10, ["Family"]),
    ("Scrabble", 1948, 2, 4, 90, 10, ["Family", "Abstract"]),
    ("Risk", 1959, 2, 6, 120, 10, ["Wargames"]),
    ("Jaipur", 2009, 2, 2, 30, 12, ["Strategy"]),
    ("Gloomhaven", 2017, 1, 4, 120, 14, ["Strategy", "Thematic"]),
]


def seed_catalog(cur):
    cat_id = {}
    for name in CATEGORIES:
        cur.execute("INSERT INTO categories (name) VALUES (%s) RETURNING category_id", (name,))
        cat_id[name] = cur.fetchone()["category_id"]

    for name, year, pmin, pmax, minutes, age, cats in GAMES:
        weight = max(0.25, round(minutes / 30, 2))  # M2: point_weight = play time / 30, at least 0.25
        cur.execute(
            """INSERT INTO games (name, release_year, min_players, max_players, avg_play_time_min, point_weight, min_age)
               VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING game_id""",
            (name, year, pmin, pmax, minutes, weight, age),
        )
        gid = cur.fetchone()["game_id"]
        for c in cats:
            cur.execute("INSERT INTO game_categories (game_id, category_id) VALUES (%s, %s)", (gid, cat_id[c]))
    print(f"      {len(CATEGORIES)} categories, {len(GAMES)} games")


# ---------------------------------------------------------------- owned_games
# Every hosting-enabled user gets 3-15 copies. Popular titles are picked more
# often (M2 section 7). Copies are added before the first game night
# (Sudenaz's nights start 2024-12-01), so every copy exists when it is played.
POPULAR = {"Catan": 3, "Ticket to Ride": 3, "Codenames": 3, "UNO": 3, "Monopoly": 2,
           "Carcassonne": 2, "Azul": 2, "Splendor": 2, "Dixit": 2}
CONDITIONS = (["new", "good", "worn", "incomplete"], [20, 60, 15, 5])
NOTES = {
    "new": ["Still in shrink wrap until recently.", None, None],
    "good": ["Sleeved cards.", "Includes the first expansion.", None, None, None],
    "worn": ["Box corners are a bit damaged.", "Well loved, all pieces there.", None],
    "incomplete": ["Missing one player colour.", "A few cards replaced with blanks."],
}
LAST_ADD = datetime(2024, 11, 30, 23, 0)


def seed_owned_games(cur):
    cur.execute("SELECT user_id, created_at FROM users WHERE hosting_enabled ORDER BY user_id")
    hosts = cur.fetchall()
    cur.execute("SELECT game_id, name FROM games ORDER BY game_id")
    games = cur.fetchall()
    if not hosts:
        raise RuntimeError("seed_owned_games: no hosting-enabled users (users seed must run first)")

    total = 0
    for h in hosts:
        k = random.randint(3, min(15, len(games)))
        # ponytail: weighted sample without replacement (Efraimidis–Spirakis key = u^(1/w))
        picked = sorted(games, key=lambda g: random.random() ** (1 / POPULAR.get(g["name"], 1)), reverse=True)[:k]
        window = max((LAST_ADD - h["created_at"]).total_seconds(), 0)
        for g in sorted(picked, key=lambda g: g["game_id"]):
            condition = random.choices(*CONDITIONS)[0]
            added = h["created_at"] + timedelta(seconds=random.uniform(0, window))
            cur.execute(
                """INSERT INTO owned_games (owner_id, game_id, condition, notes, added_at)
                   VALUES (%s, %s, %s, %s, %s)""",
                (h["user_id"], g["game_id"], condition, random.choice(NOTES[condition]), added),
            )
            total += 1
    print(f"      {total} owned games for {len(hosts)} hosts")
