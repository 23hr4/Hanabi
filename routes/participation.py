"""Joining nights, co-hosts, seat reservations and check-in. Owner: Mahmut Kartal · FR-12..FR-16"""
from pathlib import Path

from flask import Blueprint, abort, flash, g, redirect, url_for

from db import get_db
from routes.users import login_required

bp = Blueprint("participation", __name__)

CRUD_DIR = Path(__file__).resolve().parent.parent / "sql" / "crud"
LOCK_NIGHT_SQL, JOIN_NIGHT_SQL, _ = (CRUD_DIR / "participation.sql").read_text(encoding="utf-8").split(";", 2)
LEAVE_NIGHT_SQL = (CRUD_DIR / "leave_night.sql").read_text(encoding="utf-8").split(";", 2)[1]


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
