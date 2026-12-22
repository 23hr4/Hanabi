"""Game nights and sessions. Owner: Sudenaz Hasret · FR-09..FR-11

    game_nights:    scheduled --Start night--> ongoing --Complete night--> completed
                    scheduled --Cancel-------> cancelled
                    scheduled --never started, the day after ends_at--> cancelled (expire_unstarted_nights)
    game_sessions:  planned --Start session--> in_progress --Finalize (Zeynep)--> finalized
                    planned / in_progress --Cancel, or night completed with nobody checked in--> cancelled

Pages (Section 7):
    GET       /nights                      list of upcoming nights with open seats (Q-03) + my nights
    GET       /nights/<id>                 one night and its sessions
    GET/POST  /nights/new                  create a night (hosting-enabled users)
    GET/POST  /nights/<id>/edit            edit a scheduled night (host)
    POST      /nights/<id>/cancel          cancel a scheduled night (host)
    POST      /nights/<id>/start           scheduled -> ongoing (host)
    POST      /nights/<id>/complete        ongoing -> completed (host)
    GET/POST  /nights/<id>/sessions/new    add a session (host or co-host who manages sessions)
    GET/POST  /sessions/<id>/edit          edit a planned session (same people)
    POST      /sessions/<id>/cancel        cancel a session (same people)
    POST      /sessions/<id>/delete        delete a planned session nobody took a seat in (same people)
    POST      /sessions/<id>/start         planned -> in_progress (same people)
    GET       /history                     my game history (Q-05, FR-19)
"""
from datetime import date, datetime
from pathlib import Path

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from db import get_db, query
from routes.participation import add_participant, lock_night_and_session
from routes.users import login_required

bp = Blueprint("nights", __name__)

SQL_DIR = Path(__file__).resolve().parent.parent / "sql" / "queries"
Q03 = (SQL_DIR / "q03_open_nights.sql").read_text(encoding="utf-8")
Q04 = (SQL_DIR / "q04_eligible_nights.sql").read_text(encoding="utf-8")
Q05 = (SQL_DIR / "q05_game_history.sql").read_text(encoding="utf-8")

GENDERS = ("female", "male")
LEVELS = ("beginner", "intermediate", "expert")
DT_FORMAT = "%Y-%m-%dT%H:%M"  # what <input type="datetime-local"> sends


# ---------------------------------------------------------------------------
# Helpers that run inside the caller's transaction (they take a cursor).
# ---------------------------------------------------------------------------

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
    Their reserved seats are cancelled too, like in cancel_session.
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
                               AND ss.attendance = 'checked_in')
           RETURNING s.session_id""",
        {"night_id": night_id},
    )
    session_ids = [row["session_id"] for row in cur.fetchall()]
    _cancel_reserved_seats(cur, session_ids)
    return len(session_ids)


def expire_unstarted_nights(cur):
    """A night that was never started is cancelled the day after it ends,
    with its sessions and their reserved seats, the same way the Cancel button does.
    Only 'scheduled' nights change: an 'ongoing' night is left to its host,
    because check-in is only open while a night is ongoing.
    Runs when /nights or a night page is opened. Returns the number of nights cancelled.
    """
    cur.execute(
        """UPDATE game_nights
           SET status = 'cancelled'
           WHERE status = 'scheduled'
             AND ends_at::date < CURRENT_DATE
           RETURNING night_id"""
    )
    night_ids = [row["night_id"] for row in cur.fetchall()]
    if night_ids:
        cur.execute(
            """UPDATE game_sessions
               SET status = 'cancelled'
               WHERE night_id = ANY(%s)
                 AND status IN ('planned', 'in_progress')
               RETURNING session_id""",
            (night_ids,),
        )
        _cancel_reserved_seats(cur, [row["session_id"] for row in cur.fetchall()])
    return len(night_ids)


def _expire_old_nights():
    """expire_unstarted_nights() in its own transaction, before a page reads the nights."""
    conn = get_db()
    with conn, conn.cursor() as cur:
        expire_unstarted_nights(cur)


def _cancel_reserved_seats(cur, session_ids):
    """A cancelled session keeps no reserved seats (so seat counts stay right).
    A cancelled seat must have attendance = 'pending' (Mahmut's CHECK, TA note 3),
    so any check-in on it is cleared too."""
    if session_ids:
        cur.execute(
            """UPDATE session_seats
               SET status = 'cancelled',
                   attendance = 'pending',
                   checked_in_at = NULL,
                   checked_in_by = NULL
               WHERE session_id = ANY(%s)
                 AND status = 'reserved'""",
            (list(session_ids),),
        )


def _can_host():
    """Only active users with hosting turned on can create nights (FR-09)."""
    row = query("SELECT hosting_enabled AND account_status = 'active' AS ok FROM users WHERE user_id = %s",
                (g.user["user_id"],), one=True)
    return bool(row and row["ok"])


def _clashing_night(host_id, starts_at, ends_at, night_id=None):
    """Another open night of this host at the same time, or None. Back-to-back nights are fine.
    night_id is set when editing (so the night doesn't clash with itself)."""
    return query(
        """SELECT title, starts_at, ends_at FROM game_nights
           WHERE host_id = %s
             AND status IN ('scheduled', 'ongoing')
             AND night_id <> COALESCE(%s, -1)
             AND starts_at < %s AND %s < ends_at
           ORDER BY starts_at
           LIMIT 1""",
        (host_id, night_id, ends_at, starts_at), one=True,
    )


def _clash_message(clash):
    return (f"You already host \"{clash['title']}\" at that time "
            f"({clash['starts_at']:%d %b %H:%M} – {clash['ends_at']:%d %b %H:%M}).")


def _get_night_or_404(night_id):
    night = query(
        """SELECT n.*, u.username AS host_username, u.full_name AS host_name
           FROM game_nights n
           JOIN users u ON u.user_id = n.host_id
           WHERE n.night_id = %s""",
        (night_id,), one=True,
    )
    if night is None:
        abort(404)
    return night


def _can_manage_sessions(night_id, user_id):
    """The night's host, or a co-host with manages_sessions (FR-11, FR-14)."""
    row = query(
        """SELECT (n.host_id = %(uid)s
                   OR EXISTS (SELECT 1 FROM co_hosts ch
                              WHERE ch.night_id = n.night_id
                                AND ch.user_id = %(uid)s
                                AND ch.manages_sessions)) AS ok
           FROM game_nights n
           WHERE n.night_id = %(nid)s""",
        {"nid": night_id, "uid": user_id}, one=True,
    )
    return bool(row and row["ok"])


def _get_session_or_404(session_id):
    s = query(
        """SELECT s.*, n.status AS night_status, n.host_id
           FROM game_sessions s
           JOIN game_nights n ON n.night_id = s.night_id
           WHERE s.session_id = %s""",
        (session_id,), one=True,
    )
    if s is None:
        abort(404)
    return s


def _detail(night_id):
    return redirect(url_for("nights.night_detail", night_id=night_id))


def _as_form(row):
    """A database row -> the strings an HTML form shows (for the edit pages)."""
    return {k: (v.strftime(DT_FORMAT) if isinstance(v, datetime) else "" if v is None else str(v))
            for k, v in row.items()}


def _read_int(form, name, low, high, errors, required=True):
    raw = form.get(name, "").strip()
    if raw == "":
        if required:
            errors[name] = "Required."
        return None
    try:
        value = int(raw)
    except ValueError:
        errors[name] = "Enter a whole number."
        return None
    if not low <= value <= high:
        errors[name] = f"Must be between {low} and {high}."
    return value


def _read_game_id():
    """?game_id= from the URL. Not a number, or too big for INT -> None -> no filter."""
    game_id = request.args.get("game_id", type=int)
    return game_id if game_id is not None and 0 < game_id <= 2147483647 else None


def _read_datetime(form, name, errors):
    try:
        return datetime.strptime(form.get(name, ""), DT_FORMAT)
    except ValueError:
        errors[name] = "Pick a date and time."
        return None


# ---------------------------------------------------------------------------
# Form checks (NFR-05: everything is checked on the server too)
# ---------------------------------------------------------------------------

def _read_night_form(form):
    """Returns (data, errors). errors maps a field name to the message shown next to it (NFR-06)."""
    d, errors = {}, {}
    for name, max_len in (("title", 120), ("venue_name", 120), ("address", 255), ("city", 60)):
        d[name] = form.get(name, "").strip()
        if not d[name]:
            errors[name] = "Required."
        elif len(d[name]) > max_len:
            errors[name] = f"At most {max_len} characters."
    d["description"] = form.get("description", "").strip() or None

    d["starts_at"] = _read_datetime(form, "starts_at", errors)
    d["ends_at"] = _read_datetime(form, "ends_at", errors)
    if d["starts_at"] and d["starts_at"] <= datetime.now():
        errors["starts_at"] = "The night must start in the future."
    if d["starts_at"] and d["ends_at"] and d["ends_at"] <= d["starts_at"]:
        errors["ends_at"] = "The night must end after it starts."

    d["capacity"] = _read_int(form, "capacity", 2, 200, errors)
    d["min_age"] = _read_int(form, "min_age", 0, 120, errors, required=False)
    d["max_age"] = _read_int(form, "max_age", 0, 120, errors, required=False)
    if (d["min_age"] is not None and d["max_age"] is not None
            and "min_age" not in errors and "max_age" not in errors and d["max_age"] < d["min_age"]):
        errors["max_age"] = "Can't be lower than the minimum age."

    d["gender_restriction"] = form.get("gender_restriction") or None
    if d["gender_restriction"] not in (None, *GENDERS):
        errors["gender_restriction"] = "Pick one from the list."
    d["min_experience"] = form.get("min_experience") or None
    if d["min_experience"] not in (None, *LEVELS):
        errors["min_experience"] = "Pick one from the list."
    return d, errors


def _session_copies(night_id):
    """Copies that can be played at this night: active copies of the host, and of
    co-hosts who bring games (M2 Table 7)."""
    return query(
        """SELECT og.owned_game_id, g.name, g.min_players, g.max_players, u.username AS owner
           FROM game_nights n
           JOIN owned_games og ON og.is_active
                              AND (og.owner_id = n.host_id
                                   OR EXISTS (SELECT 1 FROM co_hosts ch
                                              WHERE ch.night_id = n.night_id
                                                AND ch.user_id = og.owner_id
                                                AND ch.brings_games))
           JOIN games g ON g.game_id = og.game_id
           JOIN users u ON u.user_id = og.owner_id
           WHERE n.night_id = %s
           ORDER BY g.name, u.username""",
        (night_id,),
    )


def _read_session_form(form, night, copies, session_id=None):
    """Returns (data, errors). session_id is set when editing (so the session doesn't clash with itself)."""
    d, errors = {}, {}
    by_id = {c["owned_game_id"]: c for c in copies}
    try:
        d["owned_game_id"] = int(form.get("owned_game_id", ""))
    except ValueError:
        d["owned_game_id"] = None
    copy = by_id.get(d["owned_game_id"])
    if copy is None:  # also catches a copy id that isn't the host's / a game-bringing co-host's
        errors["owned_game_id"] = "Pick a game from the list."

    d["starts_at"] = _read_datetime(form, "starts_at", errors)
    d["est_end_at"] = _read_datetime(form, "est_end_at", errors)
    if d["starts_at"] and d["est_end_at"]:
        if d["est_end_at"] <= d["starts_at"]:
            errors["est_end_at"] = "The session must end after it starts."
        elif d["starts_at"] < night["starts_at"] or d["est_end_at"] > night["ends_at"]:
            errors["starts_at"] = (f"The session must be inside the night "
                                   f"({night['starts_at']:%d %b %H:%M} – {night['ends_at']:%d %b %H:%M}).")

    high = min(copy["max_players"], night["capacity"]) if copy else night["capacity"]
    d["capacity"] = _read_int(form, "capacity", 1, high, errors)
    if copy and "capacity" in errors and d["capacity"] is not None and d["capacity"] > high:
        errors["capacity"] = f"At most {high} ({copy['name']} is for up to {copy['max_players']} players)."
    if copy and d["capacity"] is not None and d["capacity"] < copy["min_players"]:
        errors["capacity"] = f"At least {copy['min_players']} ({copy['name']} needs {copy['min_players']} or more players)."

    if session_id is not None and d["capacity"] is not None and "capacity" not in errors:
        taken = query("SELECT COUNT(*) AS n FROM session_seats WHERE session_id = %s AND status = 'reserved'",
                      (session_id,), one=True)["n"]
        if d["capacity"] < taken:
            errors["capacity"] = f"{taken} seats are already reserved; capacity can't be lower."

    # One physical copy can't be on two tables at the same time (in any night).
    if copy and not errors:
        clash = query(
            """SELECT 1 FROM game_sessions
               WHERE owned_game_id = %s
                 AND status <> 'cancelled'
                 AND session_id <> COALESCE(%s, -1)
                 AND starts_at < %s AND %s < est_end_at
               LIMIT 1""",
            (d["owned_game_id"], session_id, d["est_end_at"], d["starts_at"]), one=True,
        )
        if clash:
            errors["owned_game_id"] = "This copy is already used in another session at that time."
    return d, errors


# ---------------------------------------------------------------------------
# Pages: list and detail
# ---------------------------------------------------------------------------

@bp.route("/nights")
def list_nights():
    """List open nights (Q-03), optionally limited to eligible nights (Q-04)."""
    args = request.args
    errors = {}
    params = {"city": args.get("city", "").strip() or None, "date_from": None, "date_to": None, "game_id": None}
    for name in ("date_from", "date_to"):
        if args.get(name):
            try:
                params[name] = date.fromisoformat(args[name])
            except ValueError:
                errors[name] = "Not a valid date."
    if params["date_from"] and params["date_to"] and params["date_to"] < params["date_from"]:
        errors["date_to"] = "Can't be before the start date."
        params["date_to"] = None
    if args.get("game_id"):
        params["game_id"] = _read_game_id()

    _expire_old_nights()
    nights = query(Q03, params)
    if g.user and args.get("joinable") == "1":
        eligible_nights = query(Q04, {"user_id": g.user["user_id"]})
        eligible_ids = {night["night_id"] for night in eligible_nights}
        nights = [night for night in nights if night["night_id"] in eligible_ids]

    # games played at upcoming nights, for the filter dropdown
    games = query(
        """SELECT DISTINCT g.game_id, g.name
           FROM game_sessions s
           JOIN game_nights n ON n.night_id = s.night_id
           JOIN owned_games og ON og.owned_game_id = s.owned_game_id
           JOIN games g ON g.game_id = og.game_id
           WHERE n.status = 'scheduled' AND n.starts_at > now() AND s.status <> 'cancelled'
           ORDER BY g.name"""
    )

    my_nights, can_host = [], False
    if g.user:
        can_host = _can_host()
        my_nights = query(
            """SELECT n.night_id, n.title, n.starts_at, n.status,
                      (SELECT COUNT(*) FROM night_participants p
                       WHERE p.night_id = n.night_id AND p.status = 'joined') AS joined,
                      n.capacity
               FROM game_nights n
               WHERE n.host_id = %s AND n.status IN ('scheduled', 'ongoing')
               ORDER BY n.starts_at""",
            (g.user["user_id"],),
        )
    return render_template("nights/list.html", nights=nights, games=games, filters=args, errors=errors,
                           my_nights=my_nights, can_host=can_host)


@bp.route("/nights/<int:night_id>")
def night_detail(night_id):
    _expire_old_nights()
    night = _get_night_or_404(night_id)
    participation = query(
        """SELECT COUNT(*) AS joined, COUNT(*) FILTER (WHERE user_id = %s) > 0 AS viewer_joined
           FROM night_participants
           WHERE night_id = %s AND status = 'joined'""",
        (g.user["user_id"] if g.user else None, night_id), one=True,
    )
    sessions = query(
        """SELECT s.session_id, s.starts_at, s.est_end_at, s.capacity, s.status,
                  g.game_id, g.name AS game_name, u.username AS brought_by,
                  COUNT(ss.user_id) FILTER (WHERE ss.status = 'reserved') AS reserved,
                  COUNT(ss.user_id) AS seat_rows,
                  COUNT(*) FILTER (WHERE ss.user_id = %(viewer_id)s AND ss.status = 'reserved') > 0 AS viewer_reserved,
                  EXISTS (
                      SELECT 1 FROM session_seats r
                      JOIN game_sessions other USING (session_id)
                      WHERE r.user_id = %(viewer_id)s AND r.status = 'reserved'
                        AND other.session_id <> s.session_id AND other.status <> 'cancelled'
                        AND other.starts_at < s.est_end_at AND s.starts_at < other.est_end_at
                  ) AS viewer_overlap
           FROM game_sessions s
           JOIN owned_games og ON og.owned_game_id = s.owned_game_id
           JOIN games g ON g.game_id = og.game_id
           JOIN users u ON u.user_id = og.owner_id
           LEFT JOIN session_seats ss ON ss.session_id = s.session_id
           WHERE s.night_id = %(night_id)s
           GROUP BY s.session_id, g.game_id, u.username
           ORDER BY s.starts_at, s.session_id""",
        {"viewer_id": g.user["user_id"] if g.user else None, "night_id": night_id},
    )
    is_host = bool(g.user) and g.user["user_id"] == night["host_id"]
    can_manage = bool(g.user) and _can_manage_sessions(night_id, g.user["user_id"])
    co_host_members = []
    if is_host and night["status"] in ("scheduled", "ongoing"):
        co_host_members = query(
            """SELECT u.user_id, u.username, c.user_id IS NOT NULL AS is_co_host,
                      c.provides_venue, c.brings_games, c.manages_sessions
               FROM night_participants p
               JOIN users u ON u.user_id = p.user_id
               LEFT JOIN co_hosts c ON c.night_id = p.night_id AND c.user_id = p.user_id
               WHERE p.night_id = %s AND p.status = 'joined' AND p.user_id <> %s
               ORDER BY u.username""",
            (night_id, night["host_id"]),
        )
    return render_template("nights/detail.html", night=night, joined=participation["joined"],
                           viewer_joined=participation["viewer_joined"], sessions=sessions,
                           is_host=is_host, can_manage=can_manage, co_host_members=co_host_members,
                           now=datetime.now())


# ---------------------------------------------------------------------------
# Nights: create, edit, cancel
# ---------------------------------------------------------------------------

@bp.route("/nights/new", methods=["GET", "POST"])
@login_required
def new_night():
    if not _can_host():
        abort(403)
    errors = {}
    if request.method == "POST":
        d, errors = _read_night_form(request.form)
        if not errors:
            conn = get_db()
            with conn, conn.cursor() as cur:  # night + host as participant: both or neither
                # Lock the host first, so a double click on Save can't create the night twice.
                cur.execute("SELECT 1 FROM users WHERE user_id = %s FOR NO KEY UPDATE", (g.user["user_id"],))
                clash = _clashing_night(g.user["user_id"], d["starts_at"], d["ends_at"])
                if clash:
                    errors["starts_at"] = _clash_message(clash)
                else:
                    cur.execute(
                        """INSERT INTO game_nights (host_id, title, description, venue_name, address, city,
                                                    starts_at, ends_at, capacity,
                                                    min_age, max_age, gender_restriction, min_experience)
                           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                           RETURNING night_id""",
                        (g.user["user_id"], d["title"], d["description"], d["venue_name"], d["address"], d["city"],
                         d["starts_at"], d["ends_at"], d["capacity"],
                         d["min_age"], d["max_age"], d["gender_restriction"], d["min_experience"]),
                    )
                    night_id = cur.fetchone()["night_id"]
                    add_participant(cur, night_id, g.user["user_id"])  # Mahmut's function
            if not errors:
                flash("Your game night is created. Now add some sessions.", "success")
                return _detail(night_id)
    return render_template("nights/night_form.html", night=None, values=request.form, errors=errors)


@bp.route("/nights/<int:night_id>/edit", methods=["GET", "POST"])
@login_required
def edit_night(night_id):
    night = _get_night_or_404(night_id)
    if night["host_id"] != g.user["user_id"]:
        abort(403)
    if night["status"] != "scheduled":
        flash(f"Only a scheduled night can be edited (this one is {night['status']}).", "error")
        return _detail(night_id)

    errors = {}
    values = _as_form(night)
    if request.method == "POST":
        values = request.form
        d, errors = _read_night_form(request.form)
        if d["capacity"] is not None and "capacity" not in errors:
            joined = query("SELECT COUNT(*) AS n FROM night_participants WHERE night_id = %s AND status = 'joined'",
                           (night_id,), one=True)["n"]
            if d["capacity"] < joined:
                errors["capacity"] = f"{joined} people already joined; capacity can't be lower."
            biggest = query("SELECT COALESCE(MAX(capacity), 0) AS n FROM game_sessions "
                            "WHERE night_id = %s AND status <> 'cancelled'", (night_id,), one=True)["n"]
            if "capacity" not in errors and d["capacity"] < biggest:
                errors["capacity"] = f"A session has {biggest} seats; lower its seats first."
        if d["starts_at"] and d["ends_at"] and not errors:
            outside = query(
                """SELECT COUNT(*) AS n FROM game_sessions
                   WHERE night_id = %s AND status <> 'cancelled'
                     AND (starts_at < %s OR est_end_at > %s)""",
                (night_id, d["starts_at"], d["ends_at"]), one=True)["n"]
            if outside:
                errors["starts_at"] = f"{outside} session(s) would fall outside the new times; edit them first."
            # only when the time changes, so other fields can always be edited
            elif (d["starts_at"], d["ends_at"]) != (night["starts_at"], night["ends_at"]):
                clash = _clashing_night(g.user["user_id"], d["starts_at"], d["ends_at"], night_id)
                if clash:
                    errors["starts_at"] = _clash_message(clash)
        if not errors:
            # The WHERE repeats the rules, in case someone joined while the form was open.
            # Lock the night first (joining locks it too), so the count below is up to date.
            conn = get_db()
            with conn, conn.cursor() as cur:
                cur.execute("SELECT 1 FROM game_nights WHERE night_id = %s FOR UPDATE", (night_id,))
                cur.execute(
                    """UPDATE game_nights
                       SET title = %s, description = %s, venue_name = %s, address = %s, city = %s,
                           starts_at = %s, ends_at = %s, capacity = %s,
                           min_age = %s, max_age = %s, gender_restriction = %s, min_experience = %s
                       WHERE night_id = %s
                         AND host_id = %s
                         AND status = 'scheduled'
                         AND (SELECT COUNT(*) FROM night_participants p
                              WHERE p.night_id = game_nights.night_id AND p.status = 'joined') <= %s
                       RETURNING night_id""",
                    (d["title"], d["description"], d["venue_name"], d["address"], d["city"],
                     d["starts_at"], d["ends_at"], d["capacity"],
                     d["min_age"], d["max_age"], d["gender_restriction"], d["min_experience"],
                     night_id, g.user["user_id"], d["capacity"]),
                )
                row = cur.fetchone()
            if row:
                flash("The night is updated.", "success")
                return _detail(night_id)
            flash("The night could not be updated (someone may have joined just now). Try again.", "error")
    return render_template("nights/night_form.html", night=night, values=values, errors=errors)


@bp.route("/nights/<int:night_id>/cancel", methods=["POST"])
@login_required
def cancel_night(night_id):
    """scheduled -> cancelled, with its open sessions and their reserved seats (one transaction).
    Nights are never deleted (M2 Table 6), so this is the "D" of the CRUD."""
    night = _get_night_or_404(night_id)
    if night["host_id"] != g.user["user_id"]:
        abort(403)

    conn = get_db()
    with conn, conn.cursor() as cur:
        cur.execute(
            """UPDATE game_nights SET status = 'cancelled'
               WHERE night_id = %s AND host_id = %s AND status = 'scheduled'
               RETURNING night_id""",
            (night_id, g.user["user_id"]),
        )
        if cur.fetchone() is None:
            flash(f"Only a scheduled night can be cancelled (this one is {night['status']}).", "error")
            return _detail(night_id)
        cur.execute(
            """UPDATE game_sessions SET status = 'cancelled'
               WHERE night_id = %s AND status IN ('planned', 'in_progress')
               RETURNING session_id""",
            (night_id,),
        )
        _cancel_reserved_seats(cur, [r["session_id"] for r in cur.fetchall()])
    flash("The night is cancelled.", "success")
    return _detail(night_id)


# ---------------------------------------------------------------------------
# Night status changes (POST only, host buttons)
# ---------------------------------------------------------------------------

@bp.route("/nights/<int:night_id>/start", methods=["POST"])
@login_required
def start_night(night_id):
    """scheduled -> ongoing. Only the host, and only once the start time has come."""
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
    return _detail(night_id)


@bp.route("/nights/<int:night_id>/complete", methods=["POST"])
@login_required
def complete_night(night_id):
    """ongoing -> completed, as ONE transaction (TA note 1):
    1. the night becomes 'completed'
    2. its sessions that nobody played become 'cancelled'
    If any step fails, nothing is saved.
    Streaks are not stored: Q-10 computes them from the check-ins of completed nights.
    """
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
            return _detail(night_id)

        cancelled = cancel_empty_sessions(cur, night_id)

    msg = "The night is completed."
    if cancelled:
        msg += f" {cancelled} session(s) without checked-in players were cancelled."
    flash(msg, "success")
    return _detail(night_id)


# ---------------------------------------------------------------------------
# Sessions: add, edit, cancel, start
# ---------------------------------------------------------------------------

@bp.route("/nights/<int:night_id>/sessions/new", methods=["GET", "POST"])
@login_required
def new_session(night_id):
    night = _get_night_or_404(night_id)
    if not _can_manage_sessions(night_id, g.user["user_id"]):
        abort(403)
    if night["status"] not in ("scheduled", "ongoing"):
        flash(f"Sessions can't be added to a {night['status']} night.", "error")
        return _detail(night_id)

    copies = _session_copies(night_id)
    errors = {}
    if request.method == "POST":
        d, errors = _read_session_form(request.form, night, copies)
        if not errors:
            conn = get_db()
            with conn, conn.cursor() as cur:
                cur.execute(
                    """INSERT INTO game_sessions (night_id, owned_game_id, created_by, starts_at, est_end_at, capacity)
                       VALUES (%s, %s, %s, %s, %s, %s)""",
                    (night_id, d["owned_game_id"], g.user["user_id"], d["starts_at"], d["est_end_at"], d["capacity"]),
                )
            flash("The session is added.", "success")
            return _detail(night_id)
    return render_template("nights/session_form.html", night=night, session=None, copies=copies,
                           values=request.form, errors=errors)


@bp.route("/sessions/<int:session_id>/edit", methods=["GET", "POST"])
@login_required
def edit_session(session_id):
    is_post = request.method == "POST"
    conn = get_db()
    with conn, conn.cursor() as cur:
        if is_post:
            lock_night_and_session(cur, session_id)
        s = _get_session_or_404(session_id)
        if not _can_manage_sessions(s["night_id"], g.user["user_id"]):
            abort(403)
        if s["status"] != "planned":
            flash(f"Only a planned session can be edited (this one is {s['status']}).", "error")
            return _detail(s["night_id"])
        if s["night_status"] not in ("scheduled", "ongoing"):
            flash(f"Sessions of a {s['night_status']} night can't be edited.", "error")
            return _detail(s["night_id"])

        if query("SELECT 1 FROM session_seats WHERE session_id = %s AND attendance <> 'pending' LIMIT 1",
                 (session_id,), one=True):
            flash("Check-in has started, so this session can't be edited.", "error")
            return _detail(s["night_id"])

        night = _get_night_or_404(s["night_id"])
        copies = _session_copies(s["night_id"])
        errors, values = {}, _as_form(s)
        if is_post:
            values = request.form
            d, errors = _read_session_form(request.form, night, copies, session_id)
            if not errors and (d["starts_at"], d["est_end_at"]) != (s["starts_at"], s["est_end_at"]):
                # Take the same player locks as reservation, in user ID order.
                cur.execute(
                    """SELECT u.user_id
                       FROM users u
                       JOIN session_seats seat ON seat.user_id = u.user_id
                       WHERE seat.session_id = %s AND seat.status = 'reserved'
                       ORDER BY u.user_id
                       FOR NO KEY UPDATE OF u""",
                    (session_id,),
                )
                cur.execute(
                    """SELECT 1
                       FROM session_seats current_seat
                       JOIN session_seats other_seat ON other_seat.user_id = current_seat.user_id
                       JOIN game_sessions other ON other.session_id = other_seat.session_id
                       WHERE current_seat.session_id = %s AND current_seat.status = 'reserved'
                         AND other.session_id <> current_seat.session_id
                         AND other.status <> 'cancelled' AND other_seat.status = 'reserved'
                         AND other.starts_at < %s AND %s < other.est_end_at
                       LIMIT 1""",
                    (session_id, d["est_end_at"], d["starts_at"]),
                )
                if cur.fetchone():
                    errors["starts_at"] = "A player with a reserved seat has another session at that time."
            if not errors:
                cur.execute(
                    """UPDATE game_sessions
                       SET owned_game_id = %s, starts_at = %s, est_end_at = %s, capacity = %s
                       WHERE session_id = %s""",
                    (d["owned_game_id"], d["starts_at"], d["est_end_at"], d["capacity"], session_id),
                )
                flash("The session is updated.", "success")
                return _detail(s["night_id"])
    return render_template("nights/session_form.html", night=night, session=s, copies=copies,
                           values=values, errors=errors)


@bp.route("/sessions/<int:session_id>/cancel", methods=["POST"])
@login_required
def cancel_session(session_id):
    """planned / in_progress -> cancelled, and its reserved seats too (one transaction)."""
    s = _get_session_or_404(session_id)
    if not _can_manage_sessions(s["night_id"], g.user["user_id"]):
        abort(403)
    if s["night_status"] not in ("scheduled", "ongoing"):
        # after the night is completed, played sessions wait for the host to finalize them
        flash(f"Sessions of a {s['night_status']} night can't be cancelled.", "error")
        return _detail(s["night_id"])

    conn = get_db()
    with conn, conn.cursor() as cur:
        cur.execute(
            """UPDATE game_sessions SET status = 'cancelled'
               WHERE session_id = %s AND status IN ('planned', 'in_progress')
               RETURNING session_id""",
            (session_id,),
        )
        cancelled = cur.fetchone() is not None
        if cancelled:
            _cancel_reserved_seats(cur, [session_id])

    if cancelled:
        flash("The session is cancelled.", "success")
    else:
        flash(f"Only a planned or running session can be cancelled (this one is {s['status']}).", "error")
    return _detail(s["night_id"])


@bp.route("/sessions/<int:session_id>/delete", methods=["POST"])
@login_required
def delete_session(session_id):
    """The one real DELETE for sessions: only a planned session that nobody ever
    took a seat in (not even a cancelled seat), e.g. one added by mistake.
    Anything with seats, scores or history is cancelled instead, so nothing is lost.
    session_seats has ON DELETE CASCADE, but the NOT EXISTS means it never removes a row."""
    s = _get_session_or_404(session_id)
    if not _can_manage_sessions(s["night_id"], g.user["user_id"]):
        abort(403)
    if s["night_status"] not in ("scheduled", "ongoing"):
        flash(f"Sessions of a {s['night_status']} night can't be deleted.", "error")
        return _detail(s["night_id"])

    conn = get_db()
    with conn, conn.cursor() as cur:
        cur.execute(
            """DELETE FROM game_sessions gs
               WHERE gs.session_id = %s
                 AND gs.status = 'planned'
                 AND NOT EXISTS (SELECT 1 FROM session_seats ss
                                 WHERE ss.session_id = gs.session_id)
               RETURNING gs.session_id""",
            (session_id,),
        )
        deleted = cur.fetchone() is not None

    if deleted:
        flash("The session is deleted.", "success")
    else:
        flash("Only a planned session with no seat reservations can be deleted. Cancel it instead.", "error")
    return _detail(s["night_id"])


@bp.route("/sessions/<int:session_id>/start", methods=["POST"])
@login_required
def start_session(session_id):
    """planned -> in_progress. The host, or a co-host who manages sessions;
    the night must be ongoing and the session's start time must have come."""
    s = _get_session_or_404(session_id)
    if not _can_manage_sessions(s["night_id"], g.user["user_id"]):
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
    return _detail(s["night_id"])


# ---------------------------------------------------------------------------
# Game history (Q-05)
# ---------------------------------------------------------------------------

@bp.route("/history")
@login_required
def history():
    """GET /history?game_id=3  (Q-05, FR-19)
    The logged-in member's finalized sessions, newest first; no-shows on their own lines.
    The totals come from the same query (window functions), so they follow the game filter."""
    uid = g.user["user_id"]
    game_id = _read_game_id()
    rows = query(Q05, {"user_id": uid, "game_id": game_id})

    # games in my history, for the filter dropdown
    games = query(
        """SELECT DISTINCT ga.game_id, ga.name
           FROM session_seats ss
           JOIN game_sessions s ON s.session_id = ss.session_id
           JOIN game_nights n   ON n.night_id = s.night_id
           JOIN owned_games og  ON og.owned_game_id = s.owned_game_id
           JOIN games ga        ON ga.game_id = og.game_id
           WHERE ss.user_id = %s AND ss.status = 'reserved'
             AND ss.attendance IN ('checked_in', 'no_show')
             AND s.status = 'finalized' AND n.status <> 'cancelled'
           ORDER BY ga.name""",
        (uid,),
    )
    first = rows[0] if rows else {}
    totals = {
        "played": first.get("total_played", 0),
        "wins": first.get("total_wins", 0),
        "no_shows": first.get("total_no_shows", 0),
        "points": first.get("total_points", 0),
    }
    return render_template("nights/history.html", rows=rows, games=games, game_id=game_id, totals=totals)
