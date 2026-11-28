"""Game nights and sessions. Owner: Sudenaz Hasret · FR-09..FR-11"""
from flask import Blueprint, render_template

bp = Blueprint("nights", __name__)


@bp.route("/nights")
def list_nights():
    # placeholder page – replace with the real one
    return render_template("coming_soon.html", title="Game nights", owner="Sudenaz")
