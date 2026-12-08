"""Build data/games.csv (the game catalog used by seed/catalog_seed.py). Owner: Zehra Erdem.

Source: BoardGameGeek data from Kaggle, as republished by TidyTuesday (2022-01-25):
  https://github.com/rfordatascience/tidytuesday/tree/main/data/2022/2022-01-25
  ratings.csv (rank, thumbnail) + details.csv (players, time, age, description,
  publisher, categories), joined on the BGG id.

Run once (only when the catalog should change; the result is committed):
  python scripts/build_games_csv.py data/raw/ratings.csv data/raw/details.csv
The two raw files (~38 MB) are NOT committed (data/raw/ is in .gitignore).

Kept: the N best-ranked games whose data fits our CHECK constraints and is
realistic for a game night (1+ players, max >= min, 5–360 minutes, age 0–99).
"""
import ast
import csv
import html
import re
import sys
from pathlib import Path

N_GAMES = 2000
MAX_MINUTES = 360            # longer games (10h wargames...) are not "game night" games
DESC_CHARS = 600             # keep descriptions short

csv.field_size_limit(10**9)


def as_int(value):
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def as_list(value):
    """"['Card Game', 'Fantasy']" -> ['Card Game', 'Fantasy']"""
    if not value or value == "NA":
        return []
    try:
        return [str(x).strip() for x in ast.literal_eval(value) if str(x).strip()]
    except (ValueError, SyntaxError):
        return []


def short_text(text):
    if not text or text == "NA":
        return ""
    text = re.sub(r"\s+", " ", html.unescape(html.unescape(text))).strip()
    if len(text) <= DESC_CHARS:
        return text
    return text[:DESC_CHARS].rsplit(" ", 1)[0] + "…"


def main(ratings_path, details_path, out_path):
    ratings = {r["id"]: r for r in csv.DictReader(open(ratings_path, encoding="utf-8"))}
    details = {d["id"]: d for d in csv.DictReader(open(details_path, encoding="utf-8"))}

    rows, seen = [], set()
    for bgg_id, r in sorted(ratings.items(), key=lambda kv: as_int(kv[1]["rank"]) or 10**9):
        d = details.get(bgg_id)
        rank = as_int(r["rank"])
        if d is None or rank is None:
            continue
        pmin, pmax = as_int(d["minplayers"]), as_int(d["maxplayers"])
        minutes, age, year = as_int(d["playingtime"]), as_int(d["minage"]), as_int(d["yearpublished"])
        name = (d["primary"] or r["name"]).strip()
        if not name or len(name) > 150 or not pmin or pmin < 1 or not pmax or pmax < pmin:
            continue
        if not minutes or not 5 <= minutes <= MAX_MINUTES or (age is not None and not 0 <= age <= 99):
            continue
        if (name.lower(), year) in seen:            # UNIQUE (name, release_year)
            continue
        seen.add((name.lower(), year))
        publishers = as_list(d["boardgamepublisher"])
        image = r["thumbnail"] if r["thumbnail"].startswith("https://") and len(r["thumbnail"]) <= 500 else ""
        rows.append({
            "bgg_id": int(bgg_id), "bgg_rank": rank, "name": name, "year": year if year else "",
            "min_players": pmin, "max_players": pmax, "play_time": minutes, "min_age": age if age else "",
            "publisher": publishers[0][:100] if publishers else "",
            "categories": ";".join(c[:60] for c in as_list(d["boardgamecategory"])),
            "image_url": image, "description": short_text(d["description"]),
        })
        if len(rows) == N_GAMES:
            break

    with open(out_path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} games written to {out_path} (best BGG rank {rows[0]['bgg_rank']}, worst {rows[-1]['bgg_rank']})")


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    ratings_path = sys.argv[1] if len(sys.argv) > 1 else root / "data/raw/ratings.csv"
    details_path = sys.argv[2] if len(sys.argv) > 2 else root / "data/raw/details.csv"
    main(ratings_path, details_path, root / "data/games.csv")
