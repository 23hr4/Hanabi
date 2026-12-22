"""Hanabi – Flask application entry point. Start with:  flask run"""
import os

from flask import Flask, g, render_template, session, flash

from db import close_db, query
from routes.catalog import bp as catalog_bp
from routes.main import bp as main_bp
from routes.nights import bp as nights_bp
from routes.participation import bp as participation_bp
from routes.results import bp as results_bp
from routes.users import bp as users_bp

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "dev-only-change-me")
app.teardown_appcontext(close_db)

for bp in (main_bp, catalog_bp, users_bp, nights_bp, participation_bp, results_bp):
    app.register_blueprint(bp)

ERRORS = {
    403: ("Not allowed", "You don't have permission to do this. Log in with the right account and try again."),
    404: ("Page not found", "This page or record doesn't exist. It may have been removed, or the link is wrong."),
    500: ("Something went wrong", "The server could not finish this request. Nothing was half-saved: try again, "
                                  "and if it keeps happening, tell the team what you were doing."),
}


@app.errorhandler(403)
@app.errorhandler(404)
@app.errorhandler(500)
def error_page(e):
    """Hanabi-styled pages for abort(403) / abort(404) and unknown URLs."""
    title, text = ERRORS[e.code]
    return render_template("error.html", code=e.code, title=title, text=text), e.code


def table_exists(name):
    return query("SELECT to_regclass(%s) AS t", (f"public.{name}",), one=True)["t"] is not None


@app.before_request
def load_current_user():
    """g.user = the logged-in user (dict) or None. Every page can use it.
    A user suspended/removed while logged in is logged out on their next request."""
    g.user = None
    uid = session.get("user_id")
    if uid and table_exists("users"):
        user = query("SELECT user_id, username, full_name, role, account_status "
                     "FROM users WHERE user_id = %s", (uid,), one=True)
        if user is None or user["account_status"] != "active":
            session.clear()
            if user is not None:
                flash("Your account has been suspended. Please contact an admin.", "error")
            return
        g.user = user