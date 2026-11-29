"""Joining nights, co-hosts, seat reservations and check-in. Owner: Mahmut Kartal · FR-12..FR-16"""
from flask import Blueprint

bp = Blueprint("participation", __name__)


def add_participant(cur, night_id, user_id):
    """Insert a participant within the caller's transaction."""
    cur.execute(
        "INSERT INTO night_participants (night_id, user_id) VALUES (%s, %s)",
        (night_id, user_id),
    )


# Add your routes here, e.g.  @bp.route("/nights/<int:night_id>/join", methods=["POST"])
