"""Sample data for categories, games, game_categories and owned_games. Owner: Zehra Erdem.

Catalog: data/games.csv – the 2,000 best-ranked BoardGameGeek games (Kaggle data
republished by TidyTuesday 2022-01-25), cleaned by scripts/build_games_csv.py.
Categories are BGG's own categories (83). point_weight = play time / 30, at least 0.25.
"""
import csv
import random
from datetime import datetime, timedelta
from pathlib import Path

GAMES_CSV = Path(__file__).resolve().parent.parent / "data" / "games.csv"


def _int_or_none(value):
    return int(value) if value else None


def seed_catalog(cur):
    with open(GAMES_CSV, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    categories = sorted({c for r in rows for c in r["categories"].split(";") if c})
    cat_id = {}
    for name in categories:
        cur.execute("INSERT INTO categories (name) VALUES (%s) RETURNING category_id", (name,))
        cat_id[name] = cur.fetchone()["category_id"]

    links = []
    for r in rows:                                   # already in BGG-rank order
        minutes = int(r["play_time"])
        weight = max(0.25, round(minutes / 30, 2))   # M2: point_weight = play time / 30, at least 0.25
        cur.execute(
            """INSERT INTO games (bgg_id, name, description, release_year, min_players, max_players,
                                  avg_play_time_min, point_weight, min_age, publisher, image_url)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING game_id""",
            (int(r["bgg_id"]), r["name"], r["description"] or None, _int_or_none(r["year"]),
             int(r["min_players"]), int(r["max_players"]), minutes, weight,
             _int_or_none(r["min_age"]), r["publisher"] or None, r["image_url"] or None),
        )
        gid = cur.fetchone()["game_id"]
        links += [(gid, cat_id[c]) for c in r["categories"].split(";") if c]
    cur.executemany("INSERT INTO game_categories (game_id, category_id) VALUES (%s, %s)", links)
    print(f"      {len(categories)} categories, {len(rows)} games, {len(links)} game-category links")


# ---------------------------------------------------------------- owned_games
# Every hosting-enabled user gets 3-15 copies. Popular titles are picked more
# often (M2 section 7): games are inserted in BGG-rank order, so game_id order is
# rank order and the weight is 1/sqrt(position). Copies are added before the
# first game night (Sudenaz's nights start 2024-12-01), so every copy exists when it is played.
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
    weight = {g["game_id"]: 1 / (pos + 1) ** 0.5 for pos, g in enumerate(games)}
    if not hosts:
        raise RuntimeError("seed_owned_games: no hosting-enabled users (users seed must run first)")

    total = 0
    for h in hosts:
        k = random.randint(3, min(15, len(games)))
        # ponytail: weighted sample without replacement (Efraimidis–Spirakis key = u^(1/w))
        picked = sorted(games, key=lambda g: random.random() ** (1 / weight[g["game_id"]]), reverse=True)[:k]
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
