"""Sample data for categories, games and game_categories. Owner: Zehra Erdem.

ponytail: ~20 hand-written games so the site works today; replaced by the
Kaggle BoardGameGeek import (data/) later. Numbers are typical box values.
"""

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
