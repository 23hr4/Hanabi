"""Scores, results, leaderboard and player reports. Owner: Zeynep Battal · FR-17..FR-20"""
from flask import Blueprint, render_template

bp = Blueprint("results", __name__)


@bp.route("/leaderboard")
def leaderboard():
    # placeholder page – replace with the real one
    return render_template("coming_soon.html", title="Leaderboard", owner="Zeynep")
