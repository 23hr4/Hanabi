"""Hanabi – Flask application entry point. Start with:  flask run"""
import os

from flask import Flask, g, redirect, render_template, request, session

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
}


@app.errorhandler(403)
@app.errorhandler(404)
def error_page(e):
    """Hanabi-styled pages for abort(403) / abort(404) and unknown URLs."""
    title, text = ERRORS[e.code]
    return render_template("error.html", code=e.code, title=title, text=text), e.code


def table_exists(name):
    return query("SELECT to_regclass(%s) AS t", (f"public.{name}",), one=True)["t"] is not None


@app.before_request
def load_current_user():
    """g.user = the logged-in user (dict) or None. Every page can use it."""
    g.user = None
    uid = session.get("user_id")
    if uid and table_exists("users"):
        g.user = query("SELECT user_id, username, full_name, role FROM users WHERE user_id = %s", (uid,), one=True)


# ponytail: temporary "log in as" switcher until Şevval's real login (/login) replaces it.
@app.context_processor
def dev_users():
    if not app.debug or not table_exists("users"):
        return {"dev_users": []}
    return {"dev_users": query("SELECT user_id, username, role FROM users ORDER BY user_id LIMIT 50")}


@app.route("/dev/login-as", methods=["POST"])
def dev_login_as():
    if not app.debug:
        return "Not available", 404
    uid = request.form.get("user_id", type=int)
    if uid:
        session["user_id"] = uid
    else:
        session.pop("user_id", None)
    return redirect(request.referrer or "/")
