"""Accounts, profiles and host ratings. Owner: Şevval Tüfekçi · FR-01..FR-04 · NFR-01, NFR-02"""
import re
from datetime import date
from functools import wraps
from pathlib import Path

import bcrypt
from flask import Blueprint, abort, flash, g, redirect, render_template, request, session, url_for
from psycopg2 import errors

from db import execute, query

bp = Blueprint("users", __name__)

SQL_DIR = Path(__file__).resolve().parent.parent / "sql" / "queries"


def load_query(filename):
    """A query from sql/queries/, without its "--" comment lines and the final ";", so it can be
    used as a subquery. It is our own fixed SQL; user values still only go in through %s."""
    lines = (SQL_DIR / filename).read_text(encoding="utf-8").splitlines()
    return "\n".join(l for l in lines if not l.lstrip().startswith("--")).strip().rstrip(";")


Q06_TOP_HOSTS = load_query("q06_top_hosts.sql")
Q10_STREAKS = load_query("q10_streaks.sql")    # streaks are computed here, not stored (FR-03)

GENDERS = ("female", "male", "other")
EXPERIENCE_LEVELS = ("beginner", "intermediate", "expert")
USERNAME_RE = re.compile(r"^[A-Za-z0-9_.]{3,50}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def login_required(view):
    """Put @login_required under @bp.route(...) on any page that needs a logged-in user (NFR-01).
    Other blueprints:  from routes.users import login_required
    """
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            flash("Please log in to continue.", "error")
            return redirect(url_for("users.login", next=request.full_path.rstrip("?")))
        return view(*args, **kwargs)
    return wrapped


def safe_next(target):
    """Only redirect back to pages on this site (blocks ?next=https://evil.example)."""
    if target and target.startswith("/") and not target.startswith("//"):
        return target
    return url_for("main.home")


# ---------- form checks shared by register and profile edit (NFR-05, NFR-06) ----------

RESERVED_USERNAMES = {"edit"}         # /profile/edit would hide the profile of a user called "edit"
PHOTO_URL_RE = re.compile(r"^https?://\S+$")


def check_new_password(password, password2, errs, key="password", key2="password2"):
    if len(password) < 8:
        errs[key] = "At least 8 characters."
    elif len(password.encode()) > 72:     # bcrypt only accepts up to 72 bytes
        errs[key] = "At most 72 characters."
    if password != password2:
        errs[key2] = "Passwords do not match."


def parse_birth_date(raw, errs):
    """Returns a date, or None and puts an error into errs."""
    try:
        birth_date = date.fromisoformat(raw)
    except ValueError:
        errs["birth_date"] = "Enter your birth date."
        return None
    if not date(1900, 1, 1) < birth_date < date.today():
        errs["birth_date"] = "Enter a real birth date."
        return None
    return birth_date


# ---------- register (FR-01) ----------

@bp.route("/register", methods=["GET", "POST"])
def register():
    if g.user:
        return redirect(url_for("main.home"))

    form = request.form.to_dict() if request.method == "POST" else {}
    errs = {}

    if request.method == "POST":
        email = form.get("email", "").strip().lower()
        username = form.get("username", "").strip()
        full_name = form.get("full_name", "").strip()
        password = form.get("password", "")
        password2 = form.get("password2", "")
        birth_raw = form.get("birth_date", "")
        gender = form.get("gender", "")
        experience = form.get("experience_level", "beginner")

        # server-side validation, errors shown next to each field (NFR-05, NFR-06)
        if not EMAIL_RE.match(email) or len(email) > 255:
            errs["email"] = "Enter a valid e-mail address."
        if not USERNAME_RE.match(username):
            errs["username"] = "3–50 characters: letters, numbers, _ or ."
        elif username.lower() in RESERVED_USERNAMES:
            errs["username"] = "This username is taken."
        if not 2 <= len(full_name) <= 100:
            errs["full_name"] = "Enter your full name (2–100 characters)."
        check_new_password(password, password2, errs)
        birth_date = parse_birth_date(birth_raw, errs)
        if gender not in GENDERS:
            errs["gender"] = "Choose one."
        if experience not in EXPERIENCE_LEVELS:
            errs["experience_level"] = "Choose one."

        if not errs:
            pw_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
            try:
                row = execute(
                    """INSERT INTO users (email, password_hash, username, full_name, birth_date, gender, experience_level)
                       VALUES (LOWER(%s), %s, %s, %s, %s, %s, %s)
                       RETURNING user_id""",
                    (email, pw_hash, username, full_name, birth_date, gender, experience),
                )
            except errors.UniqueViolation as e:
                if e.diag.constraint_name == "users_email_uq":
                    errs["email"] = "An account with this e-mail already exists."
                else:
                    errs["username"] = "This username is taken."
            else:
                session.clear()
                session["user_id"] = row["user_id"]
                flash(f"Welcome to Hanabi, {username}!", "success")
                return redirect(url_for("main.home"))

    return render_template("users/register.html", form=form, errs=errs,
                           genders=GENDERS, levels=EXPERIENCE_LEVELS)


# ---------- login / logout (FR-01, NFR-01) ----------

@bp.route("/login", methods=["GET", "POST"])
def login():
    next_url = request.values.get("next", "")
    if g.user:
        return redirect(safe_next(next_url))

    login_name = ""
    error = None
    if request.method == "POST":
        login_name = request.form.get("login", "").strip()
        password = request.form.get("password", "")
        user = query(
            """SELECT user_id, username, password_hash, account_status
               FROM users
               WHERE email = LOWER(%s) OR username = %s""",
            (login_name, login_name), one=True,
        )
        # same message whether the account is missing or the password is wrong
        if user is None or not bcrypt.checkpw(password.encode()[:72], user["password_hash"].encode()):
            error = "Wrong e-mail/username or password."
        elif user["account_status"] != "active":
            error = "This account is suspended. Please contact an admin."
        else:
            session.clear()
            session["user_id"] = user["user_id"]
            flash(f"Welcome back, {user['username']}!", "success")
            return redirect(safe_next(next_url))

    return render_template("users/login.html", login_name=login_name, error=error, next_url=next_url)


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You are logged out.", "success")
    return redirect(url_for("main.home"))


# ---------- profile (FR-02, NFR-02) ----------

@bp.route("/profile")
@login_required
def profile():
    """The navbar's Profile link: go to my own profile."""
    return redirect(url_for("users.view_profile", username=g.user["username"]))


@bp.route("/profile/edit", methods=["GET", "POST"])
@login_required
def edit_profile():
    """Edit my own profile (FR-01) and change my password.
    Always the logged-in user's row: user_id comes from the session, never from the form,
    so nobody can edit someone else's profile. Two forms on one page, told apart by 'action'."""
    uid = g.user["user_id"]
    me = query(
        """SELECT username, full_name, photo_url, bio, birth_date, gender, experience_level,
                  hosting_enabled, password_hash
           FROM users WHERE user_id = %s""",
        (uid,), one=True,
    )
    form = {k: ("" if v is None else v) for k, v in me.items() if k != "password_hash"}
    errs, pw_errs = {}, {}
    action = request.form.get("action")

    if request.method == "POST" and action == "profile":
        form = request.form.to_dict()
        full_name = form.get("full_name", "").strip()
        photo_url = form.get("photo_url", "").strip() or None
        bio = form.get("bio", "").strip() or None
        experience = form.get("experience_level", "")
        gender = form.get("gender", "")
        hosting = form.get("hosting_enabled") == "on"
        form["hosting_enabled"] = hosting

        if not 2 <= len(full_name) <= 100:
            errs["full_name"] = "Enter your full name (2–100 characters)."
        if photo_url and (len(photo_url) > 500 or not PHOTO_URL_RE.match(photo_url)):
            errs["photo_url"] = "Enter a link starting with http:// or https:// (max. 500 characters)."
        if bio and len(bio) > 1000:
            errs["bio"] = "At most 1000 characters."
        if experience not in EXPERIENCE_LEVELS:
            errs["experience_level"] = "Choose one."
        if gender not in GENDERS:
            errs["gender"] = "Choose one."
        birth_date = parse_birth_date(form.get("birth_date", ""), errs)
        if me["hosting_enabled"] and not hosting:
            busy = query("""SELECT COUNT(*) AS n FROM game_nights
                            WHERE host_id = %s AND status IN ('scheduled', 'ongoing')""", (uid,), one=True)
            if busy["n"]:
                errs["hosting_enabled"] = (f"You still host {busy['n']} upcoming night"
                                           f"{'s' if busy['n'] != 1 else ''}. Cancel or finish them first.")

        if not errs:
            execute(
                """UPDATE users
                   SET full_name = %s, photo_url = %s, bio = %s, birth_date = %s, gender = %s,
                       experience_level = %s, hosting_enabled = %s
                   WHERE user_id = %s""",
                (full_name, photo_url, bio, birth_date, gender, experience, hosting, uid),
            )
            flash("Your profile was saved.", "success")
            return redirect(url_for("users.view_profile", username=me["username"]))

    elif request.method == "POST" and action == "password":
        current = request.form.get("current_password", "")
        new = request.form.get("new_password", "")
        new2 = request.form.get("new_password2", "")
        if not bcrypt.checkpw(current.encode()[:72], me["password_hash"].encode()):
            pw_errs["current_password"] = "Your current password is wrong."
        check_new_password(new, new2, pw_errs, key="new_password", key2="new_password2")
        if not pw_errs:
            new_hash = bcrypt.hashpw(new.encode(), bcrypt.gensalt()).decode()
            execute("UPDATE users SET password_hash = %s WHERE user_id = %s", (new_hash, uid))
            flash("Your password was changed.", "success")
            return redirect(url_for("users.edit_profile"))

    return render_template("users/edit_profile.html", form=form, errs=errs, pw_errs=pw_errs,
                           genders=GENDERS, levels=EXPERIENCE_LEVELS)


@bp.route("/profile/<username>")
def view_profile(username):
    """Public profile: Player tab for everyone, Host tab if hosting is enabled.
    Never shows e-mail, birth date or gender (NFR-02).
    Counts leave out cancelled nights and sessions (TA note 8)."""
    user = query(
        """SELECT user_id, username, full_name, photo_url, bio, experience_level,
                  hosting_enabled, created_at
           FROM users
           WHERE username = %s AND account_status = 'active'""",
        (username,), one=True,
    )
    if user is None:
        abort(404)
    uid = user["user_id"]
    tab = "host" if request.args.get("tab") == "host" and user["hosting_enabled"] else "player"

    # Player tab: only results of finalized sessions in nights that were not cancelled
    stats = query(
        """SELECT COALESCE(SUM(r.points_awarded), 0)  AS points,
                  COUNT(*)                            AS played,
                  COUNT(*) FILTER (WHERE r.is_winner) AS wins,
                  COUNT(DISTINCT s.night_id)          AS nights
           FROM session_results r
           JOIN session_seats ss ON ss.session_id = r.session_id AND ss.user_id = r.user_id
           JOIN game_sessions s  ON s.session_id = r.session_id
           JOIN game_nights n    ON n.night_id = s.night_id
           WHERE r.user_id = %s
             AND ss.status = 'reserved' AND ss.attendance = 'checked_in'
             AND s.status = 'finalized'
             AND n.status <> 'cancelled'""",
        (uid,), one=True,
    )
    recent = query(
        """SELECT n.starts_at, ga.game_id, ga.name AS game, r.score, r.final_rank, r.is_winner, r.points_awarded
           FROM session_results r
           JOIN game_sessions s ON s.session_id = r.session_id
           JOIN game_nights n   ON n.night_id = s.night_id
           JOIN owned_games og  ON og.owned_game_id = s.owned_game_id
           JOIN games ga        ON ga.game_id = og.game_id
           WHERE r.user_id = %s AND s.status = 'finalized' AND n.status <> 'cancelled'
           ORDER BY s.starts_at DESC
           LIMIT 5""",
        (uid,),
    )

    # Q-10 for this one member: current/longest streak and last attended night (FR-03)
    streak = query(f"SELECT * FROM ({Q10_STREAKS}) q10 WHERE q10.user_id = %s", (uid,), one=True)

    host = None
    if user["hosting_enabled"]:
        # Q-06 for this one host: at least 1 rating, no LIMIT (LIMIT NULL = all rows)
        rating = query(f"SELECT * FROM ({Q06_TOP_HOSTS}) q06 WHERE q06.user_id = %s", (1, None, uid), one=True)
        night_counts = query(
            """SELECT COUNT(*) FILTER (WHERE status <> 'cancelled') AS hosted,
                      COUNT(*) FILTER (WHERE status = 'completed') AS completed,
                      COUNT(*) FILTER (WHERE status IN ('scheduled', 'ongoing')) AS upcoming
               FROM game_nights WHERE host_id = %s""",
            (uid,), one=True,
        )
        nights = query(
            """SELECT n.night_id, n.title, n.city, n.starts_at, n.status, n.capacity,
                      (SELECT COUNT(*) FROM night_participants p
                       WHERE p.night_id = n.night_id AND p.status = 'joined') AS joined
               FROM game_nights n
               WHERE n.host_id = %s AND n.status <> 'cancelled'
               ORDER BY n.starts_at DESC
               LIMIT 8""",
            (uid,),
        )
        games = query(
            """SELECT ga.game_id, ga.name, og.condition
               FROM owned_games og JOIN games ga ON ga.game_id = og.game_id
               WHERE og.owner_id = %s AND og.is_active
               ORDER BY ga.name""",
            (uid,),
        )
        ratings = query(
            """SELECT r.stars, r.comment, r.created_at, r.updated_at,
                      u.username AS rater_username, n.title AS night_title
               FROM host_ratings r
               JOIN game_nights n ON n.night_id = r.night_id
               JOIN users u       ON u.user_id  = r.rater_id
               WHERE n.host_id = %s
               ORDER BY r.created_at DESC
               LIMIT 10""",
            (uid,),
        )
        host = dict(rating=rating, counts=night_counts, nights=nights, games=games, ratings=ratings)

    is_me = g.user is not None and g.user["user_id"] == uid
    to_rate = []
    if is_me:
        # completed nights I checked in to and did not host, with my rating if I gave one (FR-04)
        to_rate = query(
            f"""SELECT n.night_id, n.title, n.starts_at, h.username AS host_username,
                       r.rating_id, r.stars
                FROM game_nights n
                JOIN users h ON h.user_id = n.host_id
                LEFT JOIN host_ratings r ON r.night_id = n.night_id AND r.rater_id = %s
                WHERE n.status = 'completed' AND n.host_id <> %s AND {CHECKED_IN_SQL}
                ORDER BY n.starts_at DESC
                LIMIT 10""",
            (uid, uid, uid),
        )
    return render_template("users/profile.html", user=user, tab=tab, stats=stats, recent=recent, streak=streak,
                           host=host, is_me=is_me, to_rate=to_rate)


# ---------- host ratings: give / edit / delete (FR-04) ----------
# The same rules are enforced by the trigger trg_check_host_rating in the database.

# "the user (%s) has a checked-in seat, not cancelled, in a session of night n that was not cancelled"
CHECKED_IN_SQL = """EXISTS (
        SELECT 1 FROM session_seats ss
        JOIN game_sessions gs ON gs.session_id = ss.session_id
        WHERE gs.night_id = n.night_id AND gs.status <> 'cancelled'
          AND ss.user_id = %s AND ss.status = 'reserved' AND ss.attendance = 'checked_in')"""


def _night_for_rating(night_id, uid):
    """The night with its host, or 404. Also says why this user may not rate it (None = allowed)."""
    night = query(
        f"""SELECT n.night_id, n.title, n.starts_at, n.status, n.host_id, h.username AS host_username,
                   {CHECKED_IN_SQL} AS checked_in
            FROM game_nights n JOIN users h ON h.user_id = n.host_id
            WHERE n.night_id = %s""",
        (uid, night_id), one=True,
    )
    if night is None:
        abort(404)
    if night["host_id"] == uid:
        reason = "You hosted this night, so you can't rate it."
    elif night["status"] != "completed":
        reason = "You can rate the host once the night is completed."
    elif not night["checked_in"]:
        reason = "Only players who were checked in at this night can rate its host."
    else:
        reason = None
    return night, reason


@bp.route("/nights/<int:night_id>/rate", methods=["GET", "POST"])
@login_required
def rate_host(night_id):
    """Give my rating (INSERT) or change it (UPDATE): one rating per night and rater."""
    uid = g.user["user_id"]
    night, reason = _night_for_rating(night_id, uid)
    if reason:
        return render_template("users/rate.html", night=night, blocked=reason, mine=None, form={}, errs={}), 403

    mine = query("SELECT rating_id, stars, comment FROM host_ratings WHERE night_id = %s AND rater_id = %s",
                 (night_id, uid), one=True)
    form = dict(mine) if mine else {}
    errs = {}

    if request.method == "POST":
        form = request.form.to_dict()
        stars = request.form.get("stars", type=int)
        comment = form.get("comment", "").strip() or None
        if stars not in (1, 2, 3, 4, 5):
            errs["stars"] = "Choose 1 to 5 stars."
        if comment and len(comment) > 500:
            errs["comment"] = "At most 500 characters."

        if not errs:
            try:
                if mine:
                    execute("""UPDATE host_ratings SET stars = %s, comment = %s, updated_at = CURRENT_TIMESTAMP
                               WHERE rating_id = %s AND rater_id = %s""",
                            (stars, comment, mine["rating_id"], uid))
                    flash("Your rating was updated.", "success")
                else:
                    row = execute(
                        f"""INSERT INTO host_ratings (night_id, rater_id, stars, comment)
                            SELECT n.night_id, %s, %s, %s
                            FROM game_nights n
                            WHERE n.night_id = %s AND n.status = 'completed' AND n.host_id <> %s
                              AND {CHECKED_IN_SQL}
                            RETURNING rating_id""",
                        (uid, stars, comment, night_id, uid, uid),
                    )
                    if row is None:       # no longer allowed (e.g. the night changed meanwhile)
                        abort(403)
                    flash("Thanks! Your rating was saved.", "success")
            except errors.UniqueViolation:            # rated in another tab a moment ago
                flash("You already rated this night; you can edit your rating here.", "error")
                return redirect(url_for("users.rate_host", night_id=night_id))
            except errors.RaiseException:             # the trigger said no
                abort(403)
            return redirect(url_for("users.view_profile", username=g.user["username"]))

    return render_template("users/rate.html", night=night, blocked=None, mine=mine, form=form, errs=errs)


@bp.route("/nights/<int:night_id>/rate/delete", methods=["POST"])
@login_required
def delete_rating(night_id):
    """Delete my rating of this night. rater_id in WHERE: only my own rating can be deleted."""
    row = execute("DELETE FROM host_ratings WHERE night_id = %s AND rater_id = %s RETURNING rating_id",
                  (night_id, g.user["user_id"]))
    if row is None:
        abort(404)
    flash("Your rating was deleted.", "success")
    return redirect(url_for("users.view_profile", username=g.user["username"]))
