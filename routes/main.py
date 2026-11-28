"""Home page."""
from flask import Blueprint, render_template

from db import query

bp = Blueprint("main", __name__)


@bp.route("/")
def home():
    stats = query("SELECT COUNT(*) AS games, (SELECT COUNT(*) FROM categories) AS categories FROM games", one=True)
    return render_template("home.html", stats=stats)
