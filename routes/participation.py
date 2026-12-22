"""Joining nights, co-hosts, seat reservations and check-in. Owner: Mahmut Kartal · FR-12..FR-16"""
from pathlib import Path

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from db import get_db, query
from routes.users import login_required

bp = Blueprint("participation", __name__)

CRUD_DIR = Path(__file__).resolve().parent.parent / "sql" / "crud"
LOCK_NIGHT_SQL, JOIN_NIGHT_SQL, UPDATE_ATTENDANCE_SQL, _ = (
    (CRUD_DIR / "participation.sql").read_text(encoding="utf-8").split(";", 3)
)
LEAVE_NIGHT_SQL = (CRUD_DIR / "leave_night.sql").read_text(encoding="utf-8").split(";", 2)[1]
PROMOTE_CO_HOST_SQL, REMOVE_CO_HOST_SQL, UPDATE_CO_HOST_SQL, GET_CO_HOST_SQL, CO_HOST_GAME_IN_USE_SQL, _ = (
    (CRUD_DIR / "co_hosts.sql").read_text(encoding="utf-8").split(";", 5)
)
RESERVE_SEAT_SQL, CANCEL_SEAT_SQL, _ = (CRUD_DIR / "session_seats.sql").read_text(encoding="utf-8").split(";", 2)
Q07 = (CRUD_DIR.parent / "queries" / "q07_seat_availability.sql").read_text(encoding="utf-8")


def add_participant(cur, night_id, user_id):
    """Insert a participant within the caller's transaction."""
    cur.execute(
        "INSERT INTO night_participants (night_id, user_id) VALUES (%s, %s)",
        (night_id, user_id),
    )


def _lock_night(cur, params):
    cur.execute(LOCK_NIGHT_SQL, params)
    night = cur.fetchone()
    if night is None:
        abort(404)
    return night


def _co_host_game_in_use(cur, params):
    """True if a planned session of the night uses a game this co-host brings."""
    cur.execute(CO_HOST_GAME_IN_USE_SQL, params)
    return cur.fetchone() is not None


@bp.route("/nights/<int:night_id>/join", methods=["POST"])
@login_required
def join_night(night_id):
    params = {"night_id": night_id, "user_id": g.user["user_id"]}
    conn = get_db()
    with conn, conn.cursor() as cur:
        _lock_night(cur, params)
        cur.execute(JOIN_NIGHT_SQL, params)
        joined = cur.fetchone()

    if joined:
        flash("You joined the night.", "success")
    else:
        flash("Could not join this night. Check the time, capacity, and entry requirements.", "error")
    return redirect(url_for("nights.night_detail", night_id=night_id))


@bp.route("/nights/<int:night_id>/leave", methods=["POST"])
@login_required
def leave_night(night_id):
    params = {"night_id": night_id, "user_id": g.user["user_id"]}
    conn = get_db()
    with conn, conn.cursor() as cur:
        night = _lock_night(cur, params)
        if night["host_id"] == params["user_id"]:
            abort(403)
        if _co_host_game_in_use(cur, params):
            flash("Your game is used in a planned session. Change its game or cancel the session first.", "error")
            return redirect(url_for("nights.night_detail", night_id=night_id))
        cur.execute(LEAVE_NIGHT_SQL, params)
        left = cur.fetchone()

    if left:
        flash("You left the night.", "success")
    else:
        flash("You can only leave a night you joined while it is open.", "error")
    return redirect(url_for("nights.night_detail", night_id=night_id))


def _require_night_host(cur, params):
    night = _lock_night(cur, params)
    if night["host_id"] != g.user["user_id"]:
        abort(403)


def _co_host_duties():
    return {
        "provides_venue": request.form.get("provides_venue") == "1",
        "brings_games": request.form.get("brings_games") == "1",
        "manages_sessions": request.form.get("manages_sessions") == "1",
    }


@bp.route("/nights/<int:night_id>/co-hosts", methods=["POST"])
@login_required
def promote_co_host(night_id):
    params = {
        "night_id": night_id,
        "user_id": request.form.get("user_id", type=int),
        **_co_host_duties(),
    }
    conn = get_db()
    with conn, conn.cursor() as cur:
        _require_night_host(cur, params)
        cur.execute(PROMOTE_CO_HOST_SQL, params)
        promoted = cur.fetchone()

    if promoted:
        flash("Co-host added.", "success")
    else:
        flash("Choose a joined member who is not already a co-host in an open night.", "error")
    return redirect(url_for("nights.night_detail", night_id=night_id))


@bp.route("/nights/<int:night_id>/co-hosts/<int:user_id>/edit", methods=["GET", "POST"])
@login_required
def edit_co_host_duties(night_id, user_id):
    params = {"night_id": night_id, "user_id": user_id}
    if request.method == "GET":
        co_host = query(GET_CO_HOST_SQL, params, one=True)
        if co_host is None:
            abort(404)
        if co_host["host_id"] != g.user["user_id"]:
            abort(403)
        if co_host["status"] not in ("scheduled", "ongoing") or co_host["username"] is None:
            abort(404)
        return render_template("participation/edit_co_host.html", co_host=co_host)

    params.update(_co_host_duties())
    conn = get_db()
    with conn, conn.cursor() as cur:
        _require_night_host(cur, params)
        if not params["brings_games"] and _co_host_game_in_use(cur, params):
            flash("This co-host's game is used in a planned session. "
                  "Change its game or cancel the session first.", "error")
            return redirect(url_for("nights.night_detail", night_id=night_id))
        cur.execute(UPDATE_CO_HOST_SQL, params)
        updated = cur.fetchone()

    if updated:
        flash("Co-host duties updated.", "success")
    else:
        flash("Choose a joined co-host in an open night.", "error")
    return redirect(url_for("nights.night_detail", night_id=night_id))


@bp.route("/nights/<int:night_id>/co-hosts/<int:user_id>/remove", methods=["POST"])
@login_required
def remove_co_host(night_id, user_id):
    params = {"night_id": night_id, "user_id": user_id}
    conn = get_db()
    with conn, conn.cursor() as cur:
        _require_night_host(cur, params)
        if _co_host_game_in_use(cur, params):
            flash("This co-host's game is used in a planned session. "
                  "Change its game or cancel the session first.", "error")
            return redirect(url_for("nights.night_detail", night_id=night_id))
        cur.execute(REMOVE_CO_HOST_SQL, params)
        removed = cur.fetchone()

    if removed:
        flash("Co-host removed.", "success")
    else:
        flash("Could not remove this co-host. Check that the night is open.", "error")
    return redirect(url_for("nights.night_detail", night_id=night_id))


def lock_night_and_session(cur, session_id):
    # Keep night and session locks in the same order for all seat writes.
    cur.execute("""
        SELECT n.night_id
        FROM game_sessions s
        JOIN game_nights n ON n.night_id = s.night_id
        WHERE s.session_id = %s
        FOR UPDATE OF n
    """, (session_id,))
    night = cur.fetchone()
    if night is None:
        abort(404)

    cur.execute("SELECT session_id FROM game_sessions WHERE session_id = %s FOR UPDATE", (session_id,))
    if cur.fetchone() is None:
        abort(404)
    return night["night_id"]


@bp.route("/sessions/<int:session_id>/reserve", methods=["POST"])
@login_required
def reserve_seat(session_id):
    params = {"session_id": session_id, "user_id": g.user["user_id"]}
    conn = get_db()
    with conn, conn.cursor() as cur:
        night_id = lock_night_and_session(cur, session_id)
        # Serialize bookings for this player across nights.
        cur.execute("SELECT user_id FROM users WHERE user_id = %s FOR NO KEY UPDATE",
                    (params["user_id"],))
        cur.execute(Q07, params)
        availability = cur.fetchone()
        if not availability["joined_night"]:
            abort(403)

        if availability["can_reserve"]:
            cur.execute(RESERVE_SEAT_SQL, params)
            if cur.fetchone():
                flash("You reserved a seat.", "success")
            else:
                flash("You already have a seat in this session.", "error")
        elif not availability["session_open"]:
            flash("This session is closed for reservations.", "error")
        elif availability["already_reserved"]:
            flash("You already have a seat in this session.", "error")
        elif not availability["has_space"]:
            flash("This session is full.", "error")
        else:
            flash("This session overlaps one of your reservations.", "error")

    return redirect(url_for("nights.night_detail", night_id=night_id))


@bp.route("/sessions/<int:session_id>/cancel-reservation", methods=["POST"])
@login_required
def cancel_reservation(session_id):
    params = {"session_id": session_id, "user_id": g.user["user_id"]}
    conn = get_db()
    with conn, conn.cursor() as cur:
        night_id = lock_night_and_session(cur, session_id)
        cur.execute(CANCEL_SEAT_SQL, params)
        cancelled = cur.fetchone()

    if cancelled:
        flash("Your reservation was cancelled.", "success")
    else:
        flash("You can only cancel your own reservation before the session starts.", "error")
    return redirect(url_for("nights.night_detail", night_id=night_id))


@bp.route("/sessions/<int:session_id>/check-in", methods=["GET", "POST"])
@login_required
def check_in(session_id):
    actor_id = g.user["user_id"]
    is_post = request.method == "POST"
    conn = get_db()
    with conn, conn.cursor() as cur:
        if is_post:
            lock_night_and_session(cur, session_id)
        cur.execute("""
            SELECT s.session_id, s.night_id, s.starts_at, n.title AS night_title,
                   game.name AS game_name,
                   (n.status = 'ongoing' AND s.status IN ('planned', 'in_progress')
                    AND s.starts_at <= STATEMENT_TIMESTAMP()) AS check_in_open,
                   (n.host_id = %(actor_id)s OR EXISTS (
                       SELECT 1 FROM co_hosts c
                       JOIN night_participants p USING (night_id, user_id)
                       WHERE c.night_id = n.night_id AND c.user_id = %(actor_id)s
                         AND c.manages_sessions AND p.status = 'joined'
                   )) AS can_check_in
            FROM game_sessions s
            JOIN game_nights n USING (night_id)
            JOIN owned_games copy USING (owned_game_id)
            JOIN games game USING (game_id)
            WHERE s.session_id = %(session_id)s
        """, {"actor_id": actor_id, "session_id": session_id})
        session = cur.fetchone()
        if session is None:
            abort(404)
        if not session["can_check_in"]:
            abort(403)

        if is_post:
            attendance = request.form.get("attendance")
            user_id = request.form.get("user_id", type=int)
            if not user_id or attendance not in ("checked_in", "no_show"):
                flash("Choose a player and a valid attendance status.", "error")
            else:
                cur.execute(UPDATE_ATTENDANCE_SQL, {
                    "session_id": session_id, "user_id": user_id,
                    "attendance": attendance, "checked_in_by": actor_id,
                })
                if cur.fetchone():
                    flash("Attendance saved.", "success")
                else:
                    flash("This seat cannot be updated. Check the session, the reservation, "
                          "and that the player is still in the night.", "error")
            return redirect(url_for("participation.check_in", session_id=session_id))

        cur.execute("""
            SELECT u.user_id, u.username, seat.attendance, p.status = 'left' AS left_night
            FROM session_seats seat
            JOIN users u USING (user_id)
            JOIN game_sessions s USING (session_id)
            LEFT JOIN night_participants p ON p.night_id = s.night_id AND p.user_id = seat.user_id
            WHERE seat.session_id = %s AND seat.status = 'reserved'
            ORDER BY u.username
        """, (session_id,))
        seats = cur.fetchall()
    return render_template("participation/check_in.html", session=session, seats=seats)
