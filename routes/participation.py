"""Joining nights, co-hosts, seat reservations and check-in. Owner: Mahmut Kartal · FR-12..FR-16"""
from pathlib import Path

from flask import Blueprint, abort, flash, g, redirect, request, url_for

from db import get_db
from routes.users import login_required

bp = Blueprint("participation", __name__)

CRUD_DIR = Path(__file__).resolve().parent.parent / "sql" / "crud"
LOCK_NIGHT_SQL, JOIN_NIGHT_SQL, _ = (CRUD_DIR / "participation.sql").read_text(encoding="utf-8").split(";", 2)
LEAVE_NIGHT_SQL = (CRUD_DIR / "leave_night.sql").read_text(encoding="utf-8").split(";", 2)[1]
PROMOTE_CO_HOST_SQL, REMOVE_CO_HOST_SQL, _ = (CRUD_DIR / "co_hosts.sql").read_text(encoding="utf-8").split(";", 2)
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


@bp.route("/nights/<int:night_id>/co-hosts", methods=["POST"])
@login_required
def promote_co_host(night_id):
    params = {
        "night_id": night_id,
        "user_id": request.form.get("user_id", type=int),
        "provides_venue": request.form.get("provides_venue") == "1",
        "brings_games": request.form.get("brings_games") == "1",
        "manages_sessions": request.form.get("manages_sessions") == "1",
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


@bp.route("/nights/<int:night_id>/co-hosts/<int:user_id>/remove", methods=["POST"])
@login_required
def remove_co_host(night_id, user_id):
    params = {"night_id": night_id, "user_id": user_id}
    conn = get_db()
    with conn, conn.cursor() as cur:
        _require_night_host(cur, params)
        cur.execute(REMOVE_CO_HOST_SQL, params)
        removed = cur.fetchone()

    if removed:
        flash("Co-host removed.", "success")
    else:
        flash("Could not remove this co-host. Check that the night is open.", "error")
    return redirect(url_for("nights.night_detail", night_id=night_id))


def _lock_session_for_reservation(cur, session_id):
    # Lock the night first so bookings in different sessions can't overlap.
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
        night_id = _lock_session_for_reservation(cur, session_id)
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
        night_id = _lock_session_for_reservation(cur, session_id)
        cur.execute(CANCEL_SEAT_SQL, params)
        cancelled = cur.fetchone()

    if cancelled:
        flash("Your reservation was cancelled.", "success")
    else:
        flash("You can only cancel your own reservation before the session starts.", "error")
    return redirect(url_for("nights.night_detail", night_id=night_id))
