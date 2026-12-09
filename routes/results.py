"""Scores, finalizing, leaderboard and reports. Owner: Fikriye Zeynep Battal · FR-17..FR-20 · NFR-09, NFR-10"""
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from db import execute, get_db, query
from routes.nights import mark_session_finalized   # Sudenaz's helper
from routes.users import login_required            # Şevval's login

bp = Blueprint("results", __name__)


# ---------- leaderboard (Q-01, FR-19) ----------

@bp.route("/leaderboard")
def leaderboard():
    rows = query(
        """SELECT RANK() OVER (ORDER BY SUM(r.points_awarded) DESC) AS rank,
                  u.user_id, u.username,
                  SUM(r.points_awarded)                 AS points,
                  COUNT(*) FILTER (WHERE r.is_winner)   AS wins,
                  COUNT(*)                              AS games_played
           FROM session_results r
           JOIN game_sessions gs ON gs.session_id = r.session_id AND gs.status = 'finalized'
           JOIN users u          ON u.user_id = r.user_id
           WHERE u.account_status = 'active'
           GROUP BY u.user_id, u.username
           ORDER BY points DESC, wins DESC, u.username
           LIMIT 20"""
    )
    return render_template("results/leaderboard.html", rows=rows)