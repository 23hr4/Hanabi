"""Accounts, profiles and host ratings. Owner: Şevval Tüfekçi · FR-01..FR-04 · NFR-01, NFR-02"""
import re
from datetime import date
from functools import wraps

import bcrypt
from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for
from psycopg2 import errors

from db import execute, query

bp = Blueprint("users", __name__)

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
        if not 2 <= len(full_name) <= 100:
            errs["full_name"] = "Enter your full name (2–100 characters)."
        if len(password) < 8:
            errs["password"] = "At least 8 characters."
        elif len(password.encode()) > 72:  # bcrypt only accepts up to 72 bytes
            errs["password"] = "At most 72 characters."
        if password != password2:
            errs["password2"] = "Passwords do not match."
        try:
            birth_date = date.fromisoformat(birth_raw)
            if not date(1900, 1, 1) < birth_date < date.today():
                errs["birth_date"] = "Enter a real birth date."
        except ValueError:
            errs["birth_date"] = "Enter your birth date."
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


# ---------- profile (step 2) ----------

@bp.route("/profile")
def profile():
    # placeholder page – replace with the real one
    return render_template("coming_soon.html", title="Profile", owner="Şevval")
