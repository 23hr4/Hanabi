"""Sample data for session_results and player_reports. Owner: Fikriye Zeynep Battal

"""

import random
from datetime import timedelta
from routes.nights import mark_session_finalized   # Sudenaz's helper
from routes.participation import LEAVE_NIGHT_SQL   # Mahmut's "leave night" SQL


def seed_results(cur):
    # finding every checked-in seat in a planned session of a completed night
    cur.execute (
        """
        SELECT seats.session_id, seats.user_id, g.avg_play_time_min, n.host_id, gs.est_end_at
        FROM session_seats seats
        JOIN game_sessions gs ON gs.session_id = seats.session_id
        JOIN game_nights n   ON n.night_id = gs.night_id
        JOIN owned_games og  ON og.owned_game_id = gs.owned_game_id
        JOIN games g         ON g.game_id = og.game_id

        WHERE n.status = 'completed'
            AND gs.status = 'planned'
            AND seats.status = 'reserved' 
            AND seats.attendance = 'checked_in'
        ORDER BY seats.session_id, seats.user_id
        """)
    seats = cur.fetchall()

    # give each checkin player a score
    for seat in seats:
        # choose the score range from the game length. since this is just for samples the range is 0 to 2*avg_time
        score = random.randint(0, seat["avg_play_time_min"]*2) 

        # insert the seat's session_id and user_id, a random score, host_id as updated_by, est_end_at as updated_at
        cur.execute("""
            INSERT INTO session_results (session_id, user_id, score, updated_by, updated_at)
            VALUES (%s, %s, %s, %s, %s) """,

            # the values (%s, %s, %s, %s, %s)
            (seat["session_id"], seat["user_id"], score,
             seat["host_id"], seat["est_end_at"])
        )


    # keep the last 3 completed nights unfinalized, so the score entry and Finalize pages have sessions to test on
    cur.execute("""
        SELECT night_id FROM game_nights
        WHERE status = 'completed'
        ORDER BY ends_at DESC
        LIMIT 3
    """)
    open_nights = [row["night_id"] for row in cur.fetchall()]

    # set the ranks, the winners and their points (not for the open nights)
    cur.execute("""
        -- common table expression
        WITH ranked AS (
            -- rank every player inside each session, and get the game's point_weight

            SELECT sr.session_id, sr.user_id, g.point_weight,
                RANK() OVER (PARTITION BY sr.session_id ORDER BY sr.score DESC) AS player_rank
            FROM session_results sr
            JOIN game_sessions gs ON gs.session_id = sr.session_id
            JOIN owned_games og   ON og.owned_game_id = gs.owned_game_id
            JOIN games g          ON g.game_id = og.game_id
            WHERE gs.night_id <> ALL(%s)   -- skip the open nights
        )

        UPDATE session_results r
        SET final_rank     = ranked.player_rank,
            is_winner      = (ranked.player_rank = 1),
            points_awarded = CASE WHEN ranked.player_rank = 1
                                  THEN ROUND(10 * ranked.point_weight) ELSE 0 END
        FROM ranked
        WHERE r.session_id = ranked.session_id 
             AND r.user_id = ranked.user_id;
    """, (open_nights,))

    # mark the sessions with set ranks, winners and points as finalized (Sudenaz's helper)
    cur.execute("""
        SELECT DISTINCT sr.session_id, n.host_id, gs.est_end_at
        FROM session_results sr
        JOIN game_sessions gs ON gs.session_id = sr.session_id
        JOIN game_nights n    ON n.night_id = gs.night_id
        WHERE gs.night_id <> ALL(%s)   -- skip the open nights
        ORDER BY sr.session_id
    """, (open_nights,))
    sessions = cur.fetchall()

    count=0
    for session in sessions:
        if mark_session_finalized(cur, session["session_id"], session["host_id"], session["est_end_at"]):
            count += 1

    # the sessions of the open nights were played but not finalized yet, so they are in_progress (not planned)
    cur.execute("""
        UPDATE game_sessions SET status = 'in_progress'
        WHERE night_id = ANY(%s) AND status = 'planned'
    """, (open_nights,))
    in_progress = cur.rowcount

    print(f"  session_results: {len(seats)} rows, {count} sessions finalized, "
          f"nights {open_nights} left open ({in_progress} sessions in_progress)")

# ---------------- seed_reports 


DESCRIPTIONS = {
    "no_show": "Reserved a seat in our session but never came and did not cancel.",
    "cheating": "Was hiding cards and changed the score sheet when nobody was looking.",
    "harassment": "Kept making unwanted comments to another player after being asked to stop.",
    "rude_behavior": "Shouted at other players and threw game pieces after losing.",
    "other": "Left in the middle of the session and took the game box with them.",
}

def seed_reports(cur):
# about 100 reports between two players of the same completed night, in all four statuses

    # every (night, reporter, reported) pair where the reporter was checked in and the
    # reported player had a seat in the same session. was_no_show means reported didn't come
    cur.execute("""
        SELECT s.night_id, reporter.user_id AS reporter_id, reported.user_id AS reported_id,
               MAX(n.ends_at) AS ends_at,
               BOOL_OR(reported.attendance = 'no_show') AS was_no_show
        FROM session_seats reporter
        JOIN session_seats reported ON reported.session_id = reporter.session_id 
                                      AND reported.user_id <> reporter.user_id
        JOIN game_sessions s ON s.session_id = reporter.session_id
        JOIN game_nights n   ON n.night_id = s.night_id

        WHERE n.status = 'completed' 
          AND reporter.attendance = 'checked_in'
          AND reporter.status = 'reserved' 
          AND reported.status = 'reserved'
        GROUP BY s.night_id, reporter.user_id, reported.user_id
        ORDER BY s.night_id, reporter.user_id, reported.user_id
    """)
    pairs = cur.fetchall()

    if not pairs:
        print("  player_reports: no reporter/reported pairs in completed nights yet, so skipped")
        return


    # this gets the list of admin IDs, so the reports can have a reviewer
    cur.execute("SELECT user_id FROM users WHERE role = 'admin' ORDER BY user_id")
    admins = [row["user_id"] for row in cur.fetchall()] or [None]

    # 100 random reports 
    chosen = random.sample(pairs, min(100, len(pairs)))

    statuses = ["open"] * 30 + ["reviewing"] * 20 + ["resolved"] * 30 + ["dismissed"] * 20
    if admins == [None]:
        statuses = ["open"] * 100

    resolved_seen = 0
    suspended = []      # reported players whose report ended with a suspension

    for p, status in zip(chosen, statuses):
        if p["was_no_show"]:
            reason = "no_show"
        else:
            reason = random.choice(["cheating", "harassment", "rude_behavior", "other"])
        created = p["ends_at"] + timedelta(hours=random.randint(1, 48))

        action, admin, note, resolved = None, None, None, None
        if status in ("reviewing", "resolved", "dismissed"):
            admin = random.choice(admins)
        if status == "resolved":
            resolved_seen += 1
            # the first 5 resolved reports end with a suspension (not for admins), the rest with a warning
            if resolved_seen <= 5 and p["reported_id"] not in admins:
                action = "suspension"
                note = "Serious report confirmed; the account is suspended."
                suspended.append(p["reported_id"])
            else:
                action = "warning"
                note = "Talked to both players; the report is correct."
            resolved = created + timedelta(days=random.randint(1, 5))
        elif status == "dismissed":
            action = "none"
            note = "Not enough evidence."
            resolved = created + timedelta(days=random.randint(1, 5))


    # fill in each report 
        cur.execute(
            """INSERT INTO player_reports (night_id, reporter_id, reported_id, reason, description,
                                           status, action_taken, reviewed_by, admin_note,
                                           created_at, resolved_at)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
            (p["night_id"], p["reporter_id"], p["reported_id"], reason, DESCRIPTIONS[reason],
             status, action, admin, note, created, resolved),
        )

    # apply the decision to the accounts too, like the admin page does
    if suspended:
        cur.execute("UPDATE users SET account_status = 'suspended' WHERE user_id = ANY(%s)", (suspended,))
        # and take them out of upcoming nights, the same way "Leave night" does
        cur.execute("""SELECT p.night_id, p.user_id FROM night_participants p
                       JOIN game_nights n ON n.night_id = p.night_id
                       WHERE p.user_id = ANY(%s) AND p.status = 'joined' AND n.status = 'scheduled'""",
                    (suspended,))
        rows = cur.fetchall()
        for r in rows:
            cur.execute(LEAVE_NIGHT_SQL, {"night_id": r["night_id"], "user_id": r["user_id"]})
    print(f"  player_reports: {len(chosen)} rows, {len(suspended)} users suspended")