"""Sample night participants and co-hosts. Owner: Mahmut Kartal."""

import random

from seed.nights_seed import TODAY

EXPERIENCE_LEVELS = ["beginner", "intermediate", "expert"]

INSERT_PARTICIPANT = """
    INSERT INTO night_participants (night_id, user_id, joined_at)
    VALUES (%s, %s, %s)
"""


def _meets_night_conditions(user, night):
    day = night["starts_at"].date()
    birth = user["birth_date"]
    age = day.year - birth.year - ((day.month, day.day) < (birth.month, birth.day))

    return (
        (night["min_age"] is None or age >= night["min_age"])
        and (night["max_age"] is None or age <= night["max_age"])
        and (night["gender_restriction"] is None or user["gender"] == night["gender_restriction"])
        and (
            night["min_experience"] is None
            or EXPERIENCE_LEVELS.index(user["experience_level"]) >= EXPERIENCE_LEVELS.index(night["min_experience"])
        )
    )


def seed_participants(cur):
    cur.execute("""
        SELECT user_id, birth_date, gender, experience_level, created_at
        FROM users
        WHERE account_status = 'active'
        ORDER BY user_id
    """)
    users = {user["user_id"]: user for user in cur.fetchall()}

    cur.execute("SELECT DISTINCT owner_id FROM owned_games WHERE is_active")
    game_owners = {row["owner_id"] for row in cur.fetchall()}

    cur.execute("""
        SELECT night_id, host_id, starts_at, created_at, capacity, status,
               min_age, max_age, gender_restriction, min_experience
        FROM game_nights
        ORDER BY night_id
    """)
    nights = cur.fetchall()

    participant_count = co_host_count = 0
    for night in nights:
        night_id = night["night_id"]
        host_id = night["host_id"]
        host_joined_at = max(night["created_at"], users[host_id]["created_at"])
        cur.execute(INSERT_PARTICIPANT, (night_id, host_id, host_joined_at))

        join_deadline = min(night["starts_at"], TODAY)
        eligible = [
            user for user in users.values()
            if user["user_id"] != host_id
            and user["created_at"] <= join_deadline
            and _meets_night_conditions(user, night)
        ]
        guest_count = min(random.randint(1, 5), night["capacity"] - 1, len(eligible))
        guests = random.sample(eligible, guest_count)
        joined_guests = []
        for user in guests:
            earliest_join = max(host_joined_at, user["created_at"])
            joined_at = earliest_join + (join_deadline - earliest_join) * random.random()
            cur.execute(INSERT_PARTICIPANT, (night_id, user["user_id"], joined_at))
            joined_guests.append((user["user_id"], joined_at))

        participant_count += 1 + guest_count
        if joined_guests and night["status"] != "cancelled" and random.randrange(6) == 0:
            user_id, joined_at = random.choice(joined_guests)
            cur.execute("""
                INSERT INTO co_hosts (night_id, user_id, brings_games, promoted_at)
                VALUES (%s, %s, %s, %s)
            """, (night_id, user_id, user_id in game_owners, joined_at))
            co_host_count += 1

    print(f"      {participant_count} night participants, {co_host_count} co-hosts")
