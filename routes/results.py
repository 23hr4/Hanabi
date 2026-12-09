"""Scores, finalizing, leaderboard and reports. Owner: Fikriye Zeynep Battal · FR-17..FR-20 · NFR-09, NFR-10"""
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from db import execute, get_db, query
from routes.nights import mark_session_finalized   # Sudenaz's helper
from routes.users import login_required            # Şevval's login
from psycopg2 import errors  

bp = Blueprint("results", __name__)


# ---------- leaderboard (Q-01, FR-19) ----------

@bp.route("/leaderboard")
def leaderboard():
    rows = query(
        """SELECT RANK() OVER (ORDER BY SUM(r.points_awarded) DESC) AS rank,
                  u.user_id, u.username,
                  SUM(r.points_awarded)                 AS points,
                  COUNT(*) FILTER (WHERE r.is_winner)   AS wins,
                  COUNT(*)                              AS games_played
           FROM session_results r
           JOIN game_sessions gs ON gs.session_id = r.session_id AND gs.status = 'finalized'
           JOIN users u          ON u.user_id = r.user_id
           WHERE u.account_status = 'active'
           GROUP BY u.user_id, u.username
           ORDER BY points DESC, wins DESC, u.username
           LIMIT 20"""
    )
    return render_template("results/leaderboard.html", rows=rows)



#---


# ---------- helpers ----

def _get_session_or_404(session_id):
    """The session, its night, and whether the logged-in user may enter scores
    (the host, or a co-host who manages sessions). 404 if it doesn't exist."""
    uid = g.user["user_id"] if g.user else None
    s = query(
        """SELECT s.session_id, s.night_id, s.status, n.host_id, n.status AS night_status,
                  (n.host_id = %(uid)s OR EXISTS (SELECT 1 FROM co_hosts ch
                                                  WHERE ch.night_id = n.night_id
                                                    AND ch.user_id = %(uid)s
                                                    AND ch.manages_sessions)) AS can_manage
           FROM game_sessions s
           JOIN game_nights n ON n.night_id = s.night_id
           WHERE s.session_id = %(sid)s""",
        {"sid": session_id, "uid": uid}, one=True,
    )
    if s is None:
        abort(404)
    return s


# ---------- score sheet: see and enter scores (FR-17) 

@bp.route("/sessions/<int:session_id>/scores", methods=["GET", "POST"])
@login_required
def scores(session_id):
    s = _get_session_or_404(session_id)
    if not s["can_manage"]:
        abort(403)

    # every checked-in player of the session, with their score if it's already entered
    players = query(
        """SELECT u.user_id, u.username, r.score, r.final_rank, r.is_winner, r.points_awarded
           FROM session_seats ss
           JOIN users u ON u.user_id = ss.user_id
           LEFT JOIN session_results r ON r.session_id = ss.session_id AND r.user_id = ss.user_id
           WHERE ss.session_id = %s AND ss.status = 'reserved' AND ss.attendance = 'checked_in'
           ORDER BY r.score DESC NULLS LAST, u.username""",
        (session_id,),
    )

    if request.method == "POST":
        # read and check every score first (NFR-05: check on the server)
        new_scores = {}
        for p in players:
            raw = request.form.get(f"score_{p['user_id']}", "").strip()
            if raw == "":
                continue                      # left empty: not entered yet
            if not raw.isdigit():
                flash(f"Score for {p['username']} must be a whole number 0 or more.", "error")
                return redirect(url_for("results.scores", session_id=session_id))
            new_scores[p["user_id"]] = int(raw)

        conn = get_db()
        try:
            with conn, conn.cursor() as cur:     # all scores are saved together, or none
                for user_id, score in new_scores.items():
                    # CRUD upsert from sql/crud/results.sql
                    cur.execute(
                        """INSERT INTO session_results (session_id, user_id, score, updated_by)
                           SELECT seats.session_id, seats.user_id, %s, %s
                           FROM session_seats seats
                           WHERE seats.session_id = %s AND seats.user_id = %s
                             AND seats.status = 'reserved' AND seats.attendance = 'checked_in'
                           ON CONFLICT (session_id, user_id)
                           DO UPDATE SET score = EXCLUDED.score, updated_by = EXCLUDED.updated_by,
                                         updated_at = CURRENT_TIMESTAMP""",
                        (score, g.user["user_id"], session_id, user_id),
                    )
        except errors.RaiseException:            # the trigger: session is finalized (NFR-09)
            flash("This session is finalized, so its scores can't be changed.", "error")
        else:
            flash(f"Saved {len(new_scores)} score(s).", "success")
        return redirect(url_for("results.scores", session_id=session_id))

    return render_template("results/scores.html", s=s, players=players)


# ---------- finalize: ranks, winner, points, lock (FR-18, NFR-09)

@bp.route("/sessions/<int:session_id>/finalize", methods=["POST"])
@login_required
def finalize(session_id):
    s = _get_session_or_404(session_id)
    if s["host_id"] != g.user["user_id"]:       # only the host
        abort(403)

    conn = get_db()
    try:
        with conn, conn.cursor() as cur:         # one transaction: if any step fails, nothing is saved
            # every checked-in player needs a score, and there must be at least one player
            cur.execute(
                """SELECT COUNT(*) AS players, COUNT(r.user_id) AS scored
                   FROM session_seats ss
                   LEFT JOIN session_results r ON r.session_id = ss.session_id AND r.user_id = ss.user_id
                   WHERE ss.session_id = %s AND ss.status = 'reserved' AND ss.attendance = 'checked_in'""",
                (session_id,),
            )
            c = cur.fetchone()
            if c["players"] == 0:
                raise ValueError("A session without players can't be finalized.")
            if c["scored"] < c["players"]:
                raise ValueError("Enter a score for every player first.")

            # ranks, winner and points
            cur.execute(
                """WITH ranked AS (
                       SELECT sr.session_id, sr.user_id, g.point_weight,
                              RANK() OVER (ORDER BY sr.score DESC) AS player_rank
                       FROM session_results sr
                       JOIN game_sessions gs ON gs.session_id = sr.session_id
                       JOIN owned_games og   ON og.owned_game_id = gs.owned_game_id
                       JOIN games g          ON g.game_id = og.game_id
                       WHERE sr.session_id = %s
                   )
                   UPDATE session_results r
                   SET final_rank     = ranked.player_rank,
                       is_winner      = (ranked.player_rank = 1),
                       points_awarded = CASE WHEN ranked.player_rank = 1
                                             THEN ROUND(10 * ranked.point_weight) ELSE 0 END
                   FROM ranked
                   WHERE r.session_id = ranked.session_id AND r.user_id = ranked.user_id""",
                (session_id,),
            )

            # lock it (Sudenaz's helper); False = already finalized or cancelled
            if not mark_session_finalized(cur, session_id, g.user["user_id"]):
                raise ValueError("This session can't be finalized (it is already finalized or cancelled).")
    except ValueError as e:
        flash(str(e), "error")
    else:
        flash("Results are final. The leaderboard is updated.", "success")
    return redirect(url_for("results.scores", session_id=session_id))