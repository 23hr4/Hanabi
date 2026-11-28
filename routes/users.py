"""Accounts, profiles and host ratings. Owner: Şevval Tüfekçi · FR-01..FR-04"""
from flask import Blueprint, render_template

bp = Blueprint("users", __name__)


@bp.route("/profile")
def profile():
    # placeholder page – replace with the real one
    return render_template("coming_soon.html", title="Profile", owner="Şevval")
