"""Sample night participants, co-hosts, and session seats. Owner: Mahmut Kartal."""

import random
from datetime import timedelta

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
        # Leave one place for the host.
        guest_count = min(random.randint(8, 18), night["capacity"] - 1, len(eligible))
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


def seed_seats(cur):
    cur.execute("""
        SELECT night_id, user_id, joined_at
        FROM night_participants
        WHERE status = 'joined'
        ORDER BY night_id, user_id
    """)
    participants_by_night = {}
    for participant in cur.fetchall():
        participants_by_night.setdefault(participant["night_id"], []).append(participant)

    cur.execute("""
        SELECT s.session_id, s.night_id, s.starts_at, s.est_end_at, s.capacity,
               n.host_id, n.status AS night_status, g.min_players
        FROM game_sessions s
        JOIN game_nights n USING (night_id)
        JOIN owned_games og ON og.owned_game_id = s.owned_game_id
        JOIN games g ON g.game_id = og.game_id
        WHERE s.status <> 'cancelled' AND n.status <> 'cancelled'
        ORDER BY s.night_id, s.starts_at, s.session_id
    """)
    sessions = cur.fetchall()

    busy_until = {}
    seat_count = skipped_sessions = 0
    for session in sessions:
        night_id = session["night_id"]
        starts_at = session["starts_at"]
        # Keep each player's last session end time.
        available = [
            participant for participant in participants_by_night.get(night_id, [])
            if participant["joined_at"] <= starts_at
            and busy_until.get((night_id, participant["user_id"]), starts_at) <= starts_at
        ]
        player_count = min(session["capacity"], len(available))
        if player_count < session["min_players"]:
            skipped_sessions += 1
            continue

        players = random.sample(available, player_count)
        # Keep enough players to play even after no-shows.
        no_shows_left = player_count - session["min_players"]
        for player in players:
            user_id = player["user_id"]
            attendance = "pending"
            checked_in_at = checked_in_by = None
            if session["night_status"] == "completed":
                if no_shows_left > 0 and random.random() < 0.1:
                    attendance = "no_show"
                    no_shows_left -= 1
                else:
                    attendance = "checked_in"
                    checked_in_at = starts_at + timedelta(minutes=1)
                    checked_in_by = session["host_id"]

            cur.execute("""
                INSERT INTO session_seats
                    (session_id, user_id, reserved_at, attendance, checked_in_at, checked_in_by)
                VALUES (%s, %s, %s, %s, %s, %s)
            """, (session["session_id"], user_id, player["joined_at"], attendance, checked_in_at, checked_in_by))
            busy_until[(night_id, user_id)] = session["est_end_at"]
            seat_count += 1

    print(f"      {seat_count} session seats ({skipped_sessions} sessions below the player minimum)")
