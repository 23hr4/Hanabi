"""Home page: what you see depends on who you are.

Guest  -> one way in: explore the game nights.
Member -> their upcoming joined nights, plus join or host.
Host / co-host -> the nights they run, then the nights they joined, plus create or join.
"""
from pathlib import Path

from flask import Blueprint, g, render_template

from db import query

bp = Blueprint("main", __name__)

MY_NIGHTS = (Path(__file__).resolve().parent.parent / "sql" / "crud" / "my_nights.sql").read_text(encoding="utf-8")


@bp.route("/")
def home():
    if not g.user:
        return render_template("home.html", can_host=False, hosted=[], joined=[])
    uid = g.user["user_id"]
    me = query("SELECT hosting_enabled AND account_status = 'active' AS can_host FROM users WHERE user_id = %s",
               (uid,), one=True)
    nights = query(MY_NIGHTS, {"uid": uid})
    hosted = [n for n in nights if n["role"] != "player"][:4]
    joined = [n for n in nights if n["role"] == "player"][:4]
    return render_template("home.html", can_host=bool(me and me["can_host"]), hosted=hosted, joined=joined)
