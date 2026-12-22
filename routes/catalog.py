"""Game catalog and game libraries. Owner: Zehra Erdem · FR-05..FR-08

Routes
  GET  /games                         catalog: search + 20 per page + trending games/categories (Q-08)
  GET  /games/<game_id>               game detail: categories, owners, top players (Q-02)
  GET  /library                       my game library (hosts only)
  POST /library/add                   add a catalog game to my library
  POST /library/<owned_game_id>/edit  change condition / notes of my copy
  POST /library/<owned_game_id>/remove  delete my copy, or hide it if it was already played
  GET/POST /admin/games/new           admin: add a catalog game (FR-07)
  GET/POST /games/<game_id>/edit      admin: edit a catalog game and its categories (FR-07)
  POST /games/<game_id>/delete        admin: delete a catalog game nobody owns (FR-07)
"""
from pathlib import Path

import psycopg2
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from db import execute, get_db, query
from routes.users import login_required

bp = Blueprint("catalog", __name__)

PER_PAGE = 20  # NFR-03
CONDITIONS = ["new", "good", "worn", "incomplete"]   # same list as owned_games_condition_ck
SQL_DIR = Path(__file__).resolve().parent.parent / "sql" / "queries"
Q02_GAME_RANKING = (SQL_DIR / "q02_game_ranking.sql").read_text(encoding="utf-8")
Q08_TRENDING = (SQL_DIR / "q08_trending.sql").read_text(encoding="utf-8")
Q08_TRENDING_CATEGORIES = (SQL_DIR / "q08_trending_categories.sql").read_text(encoding="utf-8")


# ---------------------------------------------------------------- catalog
@bp.route("/games")
def games():
    """GET /games?q=cat&category=5&players=4&max_time=60&page=2
    Search by name, category, player count and play time (FR-05), 20 per page (NFR-03),
    most popular (best BGG rank = lowest game_id) first."""
    q = request.args.get("q", "").strip()
    category = request.args.get("category", type=int)
    players = request.args.get("players", type=int)
    max_time = request.args.get("max_time", type=int)
    page = max(request.args.get("page", 1, type=int), 1)

    rows = query(
        """SELECT g.game_id, g.name, g.min_players, g.max_players, g.avg_play_time_min, g.image_url,
                  ROUND(10 * g.point_weight) AS win_points,
                  STRING_AGG(c.name, ', ' ORDER BY c.name) AS categories,
                  COUNT(*) OVER () AS total
           FROM games g
           LEFT JOIN game_categories gc ON gc.game_id = g.game_id
           LEFT JOIN categories c ON c.category_id = gc.category_id
           WHERE g.name ILIKE %s
             AND (%s IS NULL OR EXISTS (SELECT 1 FROM game_categories f
                                        WHERE f.game_id = g.game_id AND f.category_id = %s))
             AND (%s IS NULL OR %s BETWEEN g.min_players AND g.max_players)
             AND (%s IS NULL OR g.avg_play_time_min <= %s)
           GROUP BY g.game_id
           ORDER BY g.game_id
           LIMIT %s OFFSET %s""",
        (f"%{q}%", category, category, players, players, max_time, max_time, PER_PAGE, (page - 1) * PER_PAGE),
    )
    if not rows and page > 1:
        abort(404)                                   # page number past the last page
    total = rows[0]["total"] if rows else 0
    pages = max((total + PER_PAGE - 1) // PER_PAGE, 1)
    filtered = bool(q or category or players or max_time)
    trending = query(Q08_TRENDING, (5,)) if not filtered and page == 1 else []
    trending_categories = query(Q08_TRENDING_CATEGORIES, (4,)) if trending else []
    categories = query("SELECT category_id, name FROM categories ORDER BY name")
    args = {k: v for k, v in request.args.items() if k != "page" and v}
    return render_template("catalog/games.html", games=rows, q=q, page=page, pages=pages, total=total,
                           trending=trending, trending_categories=trending_categories, categories=categories,
                           category=category, players=players, max_time=max_time, filtered=filtered, args=args)


@bp.route("/games/<int:game_id>")
def game_detail(game_id):
    """One game: details, categories, who owns it (FR-08), top players (Q-02, FR-08)."""
    game = query(
        """SELECT g.*, ROUND(10 * g.point_weight) AS win_points,
                  STRING_AGG(c.name, ', ' ORDER BY c.name) AS categories
           FROM games g
           LEFT JOIN game_categories gc ON gc.game_id = g.game_id
           LEFT JOIN categories c ON c.category_id = gc.category_id
           WHERE g.game_id = %s
           GROUP BY g.game_id""",
        (game_id,), one=True,
    )
    if game is None:
        abort(404)

    owners = query(
        """SELECT u.username, og.condition
           FROM owned_games og
           JOIN users u ON u.user_id = og.owner_id
           WHERE og.game_id = %s AND og.is_active AND u.account_status = 'active'
           ORDER BY u.username""",
        (game_id,),
    )
    ranking = query(Q02_GAME_RANKING, (game_id,))

    mine = None
    if g.user:
        mine = query("SELECT owned_game_id, is_active FROM owned_games WHERE owner_id = %s AND game_id = %s",
                     (g.user["user_id"], game_id), one=True)
    return render_template("catalog/game_detail.html", game=game, owners=owners, ranking=ranking,
                           mine=mine, can_own=_is_host(), conditions=CONDITIONS)


# ---------------------------------------------------------------- library (FR-06)
def _is_host():
    if g.user is None:
        return False
    row = query("SELECT hosting_enabled FROM users WHERE user_id = %s AND account_status = 'active'",
                (g.user["user_id"],), one=True)
    return bool(row and row["hosting_enabled"])


def _require_host():
    # @login_required on the route sends guests to /login; this only checks hosting (403)
    if not _is_host():
        abort(403)


def _form_condition_notes():
    """Server-side validation of the library form (NFR-05). Returns (condition, notes) or (None, None)."""
    condition = request.form.get("condition", "good")
    notes = request.form.get("notes", "").strip() or None
    if condition not in CONDITIONS:
        flash("Please choose a valid condition.", "error")
        return None, None
    if notes and len(notes) > 300:
        flash("Notes can be at most 300 characters.", "error")
        return None, None
    return condition, notes


@bp.route("/library")
@login_required
def library():
    if not _is_host():
        # the navbar shows "My library" to every member, so explain instead of a bare 403
        return render_template("catalog/library.html", copies=[], conditions=CONDITIONS, not_host=True)
    copies = query(
        """SELECT og.owned_game_id, og.condition, og.notes, og.added_at,
                  g.game_id, g.name, g.min_players, g.max_players, g.avg_play_time_min, g.image_url,
                  EXISTS (SELECT 1 FROM game_sessions gs WHERE gs.owned_game_id = og.owned_game_id) AS played
           FROM owned_games og
           JOIN games g ON g.game_id = og.game_id
           WHERE og.owner_id = %s AND og.is_active
           ORDER BY g.name""",
        (g.user["user_id"],),
    )
    return render_template("catalog/library.html", copies=copies, conditions=CONDITIONS)


@bp.route("/library/add", methods=["POST"])
@login_required
def library_add():
    """C: add a catalog game to my library. Re-adding a removed copy re-activates it."""
    _require_host()
    game_id = request.form.get("game_id", type=int)
    condition, notes = _form_condition_notes()
    if game_id is None or condition is None:
        return redirect(request.referrer or url_for("catalog.library"))
    old = query("SELECT is_active FROM owned_games WHERE owner_id = %s AND game_id = %s",
                (g.user["user_id"], game_id), one=True)
    if old and old["is_active"]:
        flash("This game is already in your library.", "error")
        return redirect(url_for("catalog.library"))
    try:
        # WHERE NOT is_active: only a removed copy is re-activated, an active one is never overwritten
        execute(
            """INSERT INTO owned_games (owner_id, game_id, condition, notes)
               VALUES (%s, %s, %s, %s)
               ON CONFLICT (owner_id, game_id)
               DO UPDATE SET is_active = TRUE, condition = EXCLUDED.condition, notes = EXCLUDED.notes
               WHERE NOT owned_games.is_active""",
            (g.user["user_id"], game_id, condition, notes),
        )
    except psycopg2.errors.ForeignKeyViolation:      # game_id that is not in the catalog
        abort(404)
    flash("Your old copy is back in your library." if old else "Added to your library.", "success")
    return redirect(url_for("catalog.library"))


@bp.route("/library/<int:owned_game_id>/edit", methods=["POST"])
@login_required
def library_edit(owned_game_id):
    """U: change condition / notes. owner_id in WHERE: you can only edit your own copy."""
    _require_host()
    condition, notes = _form_condition_notes()
    if condition is None:
        return redirect(url_for("catalog.library"))
    row = execute(
        """UPDATE owned_games SET condition = %s, notes = %s
           WHERE owned_game_id = %s AND owner_id = %s AND is_active
           RETURNING owned_game_id""",
        (condition, notes, owned_game_id, g.user["user_id"]),
    )
    if row is None:
        abort(403)   # not your copy (or it doesn't exist)
    flash("Saved.", "success")
    return redirect(url_for("catalog.library"))


@bp.route("/library/<int:owned_game_id>/remove", methods=["POST"])
@login_required
def library_remove(owned_game_id):
    """D: delete the copy; if it was played in a session the FK (ON DELETE RESTRICT on
    game_sessions) blocks it, so we only hide it (is_active = FALSE) and history stays valid."""
    _require_host()
    params = (owned_game_id, g.user["user_id"])
    try:
        row = execute("DELETE FROM owned_games WHERE owned_game_id = %s AND owner_id = %s RETURNING owned_game_id", params)
        message = "Removed from your library."
    except psycopg2.errors.ForeignKeyViolation:
        row = execute("UPDATE owned_games SET is_active = FALSE WHERE owned_game_id = %s AND owner_id = %s "
                      "RETURNING owned_game_id", params)
        message = "This copy was played in past sessions, so it was hidden from your library instead of deleted."
    if row is None:
        abort(403)
    flash(message, "success")
    return redirect(url_for("catalog.library"))


# ---------------------------------------------------------------- admin catalog (FR-07)
def _require_admin():
    if g.user["role"] != "admin":
        abort(403)


def _read_game_form(form):
    """Server-side checks of the game form. Returns (values, errors); same rules as the CHECKs in 03_games.sql."""
    v = {k: form.get(k, "").strip() for k in ("name", "release_year", "min_players", "max_players",
                                               "avg_play_time_min", "min_age", "publisher", "description")}
    errors = {}
    if not v["name"] or len(v["name"]) > 150:
        errors["name"] = "Name is required (max 150 characters)."
    for key, low, high, required in (("min_players", 1, 99, True), ("max_players", 1, 99, True),
                                     ("avg_play_time_min", 1, 1440, True), ("release_year", 1800, 2100, False),
                                     ("min_age", 0, 99, False)):
        if not v[key]:
            v[key] = None
            if required:
                errors[key] = "Required."
            continue
        try:
            v[key] = int(v[key])
            if not low <= v[key] <= high:
                raise ValueError
        except ValueError:
            errors[key] = f"Enter a whole number between {low} and {high}."
    if "min_players" not in errors and "max_players" not in errors and v["max_players"] < v["min_players"]:
        errors["max_players"] = "Max players can't be smaller than min players."
    if len(v["publisher"]) > 100:
        errors["publisher"] = "Max 100 characters."
    v["publisher"] = v["publisher"] or None
    v["description"] = v["description"] or None
    v["categories"] = [int(c) for c in form.getlist("categories") if c.isdigit()]
    return v, errors


def _save_game(game_id, v):
    """INSERT or UPDATE the game and replace its categories in ONE transaction.
    point_weight is derived from the play time (FR-07): minutes / 30, at least 0.25."""
    conn = get_db()
    with conn, conn.cursor() as cur:                 # all statements or none
        params = (v["name"], v["release_year"], v["min_players"], v["max_players"], v["avg_play_time_min"],
                  v["avg_play_time_min"], v["min_age"], v["publisher"], v["description"])
        if game_id is None:
            cur.execute(
                """INSERT INTO games (name, release_year, min_players, max_players, avg_play_time_min,
                                      point_weight, min_age, publisher, description)
                   VALUES (%s, %s, %s, %s, %s, GREATEST(0.25, ROUND(%s / 30.0, 2)), %s, %s, %s)
                   RETURNING game_id""", params)
        else:
            cur.execute(
                """UPDATE games SET name = %s, release_year = %s, min_players = %s, max_players = %s,
                          avg_play_time_min = %s, point_weight = GREATEST(0.25, ROUND(%s / 30.0, 2)),
                          min_age = %s, publisher = %s, description = %s
                   WHERE game_id = %s
                   RETURNING game_id""", params + (game_id,))
        game_id = cur.fetchone()["game_id"]
        cur.execute("DELETE FROM game_categories WHERE game_id = %s", (game_id,))
        for category_id in v["categories"]:
            cur.execute("""INSERT INTO game_categories (game_id, category_id)
                           SELECT %s, category_id FROM categories WHERE category_id = %s""",
                        (game_id, category_id))
    return game_id


def _game_form(game_id):
    _require_admin()
    game = None
    if game_id is not None:
        game = query("SELECT * FROM games WHERE game_id = %s", (game_id,), one=True)
        if game is None:
            abort(404)
    errors = {}
    if request.method == "POST":
        values, errors = _read_game_form(request.form)
        if not errors:
            try:
                game_id = _save_game(game_id, values)
            except psycopg2.errors.UniqueViolation:      # games_name_year_uq
                errors["name"] = "A game with this name and year is already in the catalog."
            else:
                flash("Game saved.", "success")
                return redirect(url_for("catalog.game_detail", game_id=game_id))
        selected = values["categories"]
        values = {k: ("" if val is None else val) for k, val in values.items()}
    else:
        values = {k: ("" if val is None else val) for k, val in (game or {}).items()}
        selected = [r["category_id"] for r in query(
            "SELECT category_id FROM game_categories WHERE game_id = %s", (game_id,))] if game else []
    categories = query("SELECT category_id, name FROM categories ORDER BY name")
    return render_template("catalog/game_form.html", game=game, values=values, errors=errors,
                           categories=categories, selected=selected)


@bp.route("/admin/games/new", methods=["GET", "POST"])
@login_required
def game_new():
    return _game_form(None)


@bp.route("/games/<int:game_id>/edit", methods=["GET", "POST"])
@login_required
def game_edit(game_id):
    return _game_form(game_id)


@bp.route("/games/<int:game_id>/delete", methods=["POST"])
@login_required
def game_delete(game_id):
    """A game that is in someone's library can't be deleted: owned_games.game_id is ON DELETE RESTRICT."""
    _require_admin()
    try:
        row = execute("DELETE FROM games WHERE game_id = %s RETURNING name", (game_id,))
    except psycopg2.errors.ForeignKeyViolation:
        flash("This game is in members' libraries, so it can't be deleted.", "error")
        return redirect(url_for("catalog.game_detail", game_id=game_id))
    if row is None:
        abort(404)
    flash(f"{row['name']} was deleted from the catalog.", "success")
    return redirect(url_for("catalog.games"))
