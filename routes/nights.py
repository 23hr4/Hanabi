"""Game nights and sessions. Owner: Sudenaz Hasret · FR-09..FR-11

    game_nights:    scheduled --Start night--> ongoing --Complete night--> completed
                    scheduled --Cancel-------> cancelled
    game_sessions:  planned --Start session--> in_progress --Finalize (Zeynep)--> finalized
                    planned / in_progress --(night completed, nobody checked in)--> cancelled
"""
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from db import get_db, query

bp = Blueprint("nights", __name__)


def mark_session_finalized(cur, session_id, host_id, finalized_at=None):
    """Mark a session's results as final, within the caller's transaction (FR-18).

    finalized_by = host_id, finalized_at = the given time, or now if None.
    Only the night's host can finalize, and only a 'planned' or 'in_progress' session.
    Returns True if the session was finalized, False if not (wrong host, or it was
    already finalized or cancelled). Write the scores first: once a session is
    finalized, the session_results trigger rejects any change to its results.
    """
    cur.execute(
        """UPDATE game_sessions s
           SET status = 'finalized',
               finalized_by = %s,
               finalized_at = COALESCE(%s::timestamp, CURRENT_TIMESTAMP)
           FROM game_nights n
           WHERE s.session_id = %s
             AND n.night_id = s.night_id
             AND n.host_id = %s
             AND s.status IN ('planned', 'in_progress')
           RETURNING s.session_id""",
        (host_id, finalized_at, session_id, host_id),
    )
    return cur.fetchone() is not None


def cancel_empty_sessions(cur, night_id=None):
    """Cancel the sessions of completed nights that nobody played (TA note 1, sample data).

    A session counts as played if at least one seat is still reserved and checked in.
    Only sessions that are still 'planned' or 'in_progress' change; finalized ones stay.
    night_id=None does it for every completed night (used by the seed).
    Returns the number of sessions cancelled.
    """
    cur.execute(
        """UPDATE game_sessions s
           SET status = 'cancelled'
           FROM game_nights n
           WHERE n.night_id = s.night_id
             AND n.status = 'completed'
             AND (%(night_id)s::int IS NULL OR s.night_id = %(night_id)s::int)
             AND s.status IN ('planned', 'in_progress')
             AND NOT EXISTS (SELECT 1
                             FROM session_seats ss
                             WHERE ss.session_id = s.session_id
                               AND ss.status = 'reserved'
                               AND ss.attendance = 'checked_in')""",
        {"night_id": night_id},
    )
    return cur.rowcount


# ---------------------------------------------------------------------------
# Small helpers for the routes
# ---------------------------------------------------------------------------

def _require_user():
    # TODO: replace with @login_required (from routes.users import login_required)
    # once Şevval's login PR is in main. Until then: use the "log in as" menu.
    if g.user is None:
        abort(403)


def _get_night_or_404(night_id):
    night = query("SELECT night_id, host_id, status, starts_at, ends_at FROM game_nights WHERE night_id = %s",
                  (night_id,), one=True)
    if night is None:
        abort(404)
    return night


def _back(night_id):
    # ponytail: the night detail page comes on 9 Dec; until then go back where the button was.
    return redirect(request.referrer or url_for("nights.list_nights"))


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------

@bp.route("/nights")
def list_nights():
    # placeholder page – replace with the real one
    return render_template("coming_soon.html", title="Game nights", owner="Sudenaz")


# ---------------------------------------------------------------------------
# Status changes (POST only, host buttons)
# ---------------------------------------------------------------------------

@bp.route("/nights/<int:night_id>/start", methods=["POST"])
def start_night(night_id):
    """scheduled -> ongoing. Only the host, and only once the start time has come."""
    _require_user()
    night = _get_night_or_404(night_id)
    if night["host_id"] != g.user["user_id"]:
        abort(403)

    conn = get_db()
    with conn, conn.cursor() as cur:
        # The WHERE repeats every rule, so two clicks at once can't both succeed.
        cur.execute(
            """UPDATE game_nights
               SET status = 'ongoing'
               WHERE night_id = %s
                 AND host_id = %s
                 AND status = 'scheduled'
                 AND starts_at <= now()
               RETURNING night_id""",
            (night_id, g.user["user_id"]),
        )
        started = cur.fetchone() is not None

    if started:
        flash("The night has started.", "success")
    elif night["status"] != "scheduled":
        flash(f"Only a scheduled night can be started (this one is {night['status']}).", "error")
    else:
        flash(f"The night can't start before {night['starts_at']:%d %b %Y %H:%M}.", "error")
    return _back(night_id)


@bp.route("/nights/<int:night_id>/complete", methods=["POST"])
def complete_night(night_id):
    """ongoing -> completed, as ONE transaction (TA notes 1 and 2):
    1. the night becomes 'completed'
    2. its sessions that nobody played become 'cancelled'
    3. the streaks of the players who checked in are updated (Şevval's function)
    If any step fails, nothing is saved.
    """
    _require_user()
    night = _get_night_or_404(night_id)
    if night["host_id"] != g.user["user_id"]:
        abort(403)

    conn = get_db()
    with conn, conn.cursor() as cur:
        cur.execute(
            """UPDATE game_nights
               SET status = 'completed'
               WHERE night_id = %s
                 AND host_id = %s
                 AND status = 'ongoing'
               RETURNING night_id""",
            (night_id, g.user["user_id"]),
        )
        if cur.fetchone() is None:
            flash(f"Only an ongoing night can be completed (this one is {night['status']}).", "error")
            return _back(night_id)

        cancelled = cancel_empty_sessions(cur, night_id)

        # TODO will be uncommented once Şevval's update_streaks() is in main. Until then, the nightly streaks are not updated.
        # from routes.users import update_streaks
        # update_streaks(cur, night_id)

    msg = "The night is completed."
    if cancelled:
        msg += f" {cancelled} session(s) without checked-in players were cancelled."
    flash(msg, "success")
    return _back(night_id)


@bp.route("/sessions/<int:session_id>/start", methods=["POST"])
def start_session(session_id):
    """planned -> in_progress. The host, or a co-host who manages sessions;
    the night must be ongoing and the session's start time must have come."""
    _require_user()
    s = query(
        """SELECT s.session_id, s.night_id, s.status, s.starts_at, n.status AS night_status,
                  (n.host_id = %(uid)s OR EXISTS (SELECT 1 FROM co_hosts ch
                                                  WHERE ch.night_id = n.night_id
                                                    AND ch.user_id = %(uid)s
                                                    AND ch.manages_sessions)) AS can_manage
           FROM game_sessions s
           JOIN game_nights n ON n.night_id = s.night_id
           WHERE s.session_id = %(sid)s""",
        {"sid": session_id, "uid": g.user["user_id"]}, one=True,
    )
    if s is None:
        abort(404)
    if not s["can_manage"]:
        abort(403)

    conn = get_db()
    with conn, conn.cursor() as cur:
        cur.execute(
            """UPDATE game_sessions s
               SET status = 'in_progress'
               FROM game_nights n
               WHERE s.session_id = %s
                 AND n.night_id = s.night_id
                 AND n.status = 'ongoing'
                 AND s.status = 'planned'
                 AND s.starts_at <= now()
               RETURNING s.session_id""",
            (session_id,),
        )
        started = cur.fetchone() is not None

    if started:
        flash("The session has started.", "success")
    elif s["status"] != "planned":
        flash(f"Only a planned session can be started (this one is {s['status']}).", "error")
    elif s["night_status"] != "ongoing":
        flash("Start the night first.", "error")
    else:
        flash(f"The session can't start before {s['starts_at']:%H:%M}.", "error")
    return _back(s["night_id"])