"""Game catalog and game libraries. Owner: Zehra Erdem · FR-05..FR-08"""
from flask import Blueprint, render_template, request

from db import query

bp = Blueprint("catalog", __name__)

PER_PAGE = 20  # NFR-03


@bp.route("/games")
def games():
    """GET /games?q=cat&page=2  →  SELECT on games (+ categories), search by name, 20 per page."""
    q = request.args.get("q", "").strip()
    page = max(request.args.get("page", 1, type=int), 1)

    rows = query(
        """SELECT g.game_id, g.name, g.min_players, g.max_players, g.avg_play_time_min,
                  ROUND(10 * g.point_weight) AS win_points,
                  STRING_AGG(c.name, ', ' ORDER BY c.name) AS categories,
                  COUNT(*) OVER () AS total
           FROM games g
           LEFT JOIN game_categories gc ON gc.game_id = g.game_id
           LEFT JOIN categories c ON c.category_id = gc.category_id
           WHERE g.name ILIKE %s
           GROUP BY g.game_id
           ORDER BY g.name
           LIMIT %s OFFSET %s""",
        (f"%{q}%", PER_PAGE, (page - 1) * PER_PAGE),
    )
    total = rows[0]["total"] if rows else 0
    pages = max((total + PER_PAGE - 1) // PER_PAGE, 1)
    return render_template("catalog/games.html", games=rows, q=q, page=page, pages=pages, total=total)
