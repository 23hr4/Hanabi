"""Game nights and sessions. Owner: Sudenaz Hasret · FR-09..FR-11"""
from flask import Blueprint, render_template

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


@bp.route("/nights")
def list_nights():
    # placeholder page – replace with the real one
    return render_template("coming_soon.html", title="Game nights", owner="Sudenaz")
