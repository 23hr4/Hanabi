"""
Seed data for host_ratings (up to 3000 rows; fewer if there are not enough eligible pairs).

  - only for completed nights
  - only raters with at least one checked-in seat in that night
  - never the host of that night
  - at most one rating per (night, rater)

Runs after users, game_nights, game_sessions and session_seats are seeded.
Uses a fixed random seed so everyone gets the same data.
"""
import random
from datetime import timedelta

TARGET_COUNT = 3000

COMMENTS_GOOD = [
    "Harika bir geceydi, kesinlikle tekrar gelirim.",
    "Çok iyi organize edilmişti, oyunlar da süperdi.",
    "Host çok ilgiliydi, kuralları güzel anlattı.",
    "Mekan güzeldi, herkes çok eğlendi.",
    "Great host, everything was on time.",
]
COMMENTS_OK = [
    "Fena değildi ama biraz geç başladık.",
    "Oyunlar güzeldi, mekan biraz kalabalıktı.",
    "İdare eder, bir dahaki daha iyi olabilir.",
]
COMMENTS_BAD = [
    "Organizasyon dağınıktı.",
    "Çok bekledik, oturumlar karıştı.",
]


def pick_stars(rng):
    # Most ratings are positive, like real platforms
    return rng.choices([5, 4, 3, 2, 1], weights=[40, 33, 15, 7, 5])[0]


def pick_comment(rng, stars):
    if rng.random() < 0.35:          # ~35% leave no comment
        return None
    if stars >= 4:
        return rng.choice(COMMENTS_GOOD)
    if stars == 3:
        return rng.choice(COMMENTS_OK)
    return rng.choice(COMMENTS_BAD)


def seed_host_ratings(cur):
    rng = random.Random(42)

    # Every eligible (night, rater) pair: completed night, checked-in, not the host.
    # ORDER BY keeps the order identical on every machine.
    cur.execute("""
        SELECT DISTINCT n.night_id, ss.user_id AS rater_id, n.ends_at
        FROM game_nights n
        JOIN game_sessions gs ON gs.night_id = n.night_id
        JOIN session_seats ss ON ss.session_id = gs.session_id
        WHERE n.status = 'completed'
          AND gs.status <> 'cancelled'
          AND ss.status = 'reserved'
          AND ss.attendance = 'checked_in'
          AND ss.user_id <> n.host_id
        ORDER BY n.night_id, rater_id
    """)
    pairs = cur.fetchall()

    chosen = rng.sample(pairs, min(TARGET_COUNT, len(pairs)))

    rows = []
    for p in chosen:
        stars = pick_stars(rng)
        comment = pick_comment(rng, stars)
        # rated 1 hour to 5 days after the night ended
        created_at = p["ends_at"] + timedelta(hours=rng.randint(1, 120))
        # ~10% edited their rating later
        updated_at = None
        if rng.random() < 0.10:
            updated_at = created_at + timedelta(days=rng.randint(1, 10))
        rows.append((p["night_id"], p["rater_id"], stars, comment, created_at, updated_at))

    cur.executemany("""
        INSERT INTO host_ratings (night_id, rater_id, stars, comment, created_at, updated_at)
        VALUES (%s, %s, %s, %s, %s, %s)
    """, rows)

    print(f"host_ratings: {len(rows)} rows (from {len(pairs)} eligible pairs)")


if __name__ == "__main__":
    # Quick standalone run: python -m seed.host_ratings_seed
    from db import get_connection
    with get_connection() as conn:
        seed_host_ratings(conn)