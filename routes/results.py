"""Scores, finalizing, leaderboard and reports. Owner: Fikriye Zeynep Battal · FR-17..FR-20 · NFR-09, NFR-10"""
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from db import execute, get_db, query
from routes.nights import mark_session_finalized   # Sudenaz's helper
from routes.users import login_required, load_query, Q06_TOP_HOSTS   # Şevval's login, query loader, Q-06
from routes.participation import LEAVE_NIGHT_SQL   # Mahmut's "leave night" SQL
from psycopg2 import errors  

bp = Blueprint("results", __name__)
REASONS = ("no_show", "cheating", "harassment", "rude_behavior", "other")
STATUSES = ("open", "reviewing", "resolved", "dismissed")
ACTIONS = ("none", "warning", "suspension", "removal")

# the same SQL as the file, so the page and file always match
Q01_LEADERBOARD = load_query("q01_leaderboard.sql")  
Q09_PROBLEM_PLAYERS = load_query("q09_problem_players.sql")


# ---------- leaderboard (Q-01, FR-19) ----------

@bp.route("/leaderboard")
def leaderboard():
    rows = query(Q01_LEADERBOARD)
    # Q-06 (FR-04): top 10 hosts by average stars, only hosts with at least 5 ratings
    top_hosts = query(Q06_TOP_HOSTS, (5, 10))
    return render_template("results/leaderboard.html", rows=rows, top_hosts=top_hosts)


# ---------- helpers ----

def _get_session_or_404(session_id):
    """The session, its night, and whether the logged-in user may enter scores
    (the host, or a co-host who manages sessions). 404 if it doesn't exist."""
    uid = g.user["user_id"] if g.user else None
    s = query(
        """SELECT s.session_id, s.night_id, s.status, n.host_id, n.status AS night_status,
                  (n.host_id = %(uid)s OR EXISTS (SELECT 1 FROM co_hosts ch
                                                  WHERE ch.night_id = n.night_id
                                                    AND ch.user_id = %(uid)s
                                                    AND ch.manages_sessions)) AS can_manage
           FROM game_sessions s
           JOIN game_nights n ON n.night_id = s.night_id
           WHERE s.session_id = %(sid)s""",
        {"sid": session_id, "uid": uid}, one=True,
    )
    if s is None:
        abort(404)
    return s


# ---------- score sheet, see and enter scores (FR-17) 

@bp.route("/sessions/<int:session_id>/scores", methods=["GET", "POST"])
@login_required
def scores(session_id):
    s = _get_session_or_404(session_id)
    if not s["can_manage"]:
        abort(403)

    # every checked-in player of the session, with their score if it's already entered
    players = query(
        """SELECT u.user_id, u.username, r.score, r.final_rank, r.is_winner, r.points_awarded
           FROM session_seats ss
           JOIN users u ON u.user_id = ss.user_id
           LEFT JOIN session_points r ON r.session_id = ss.session_id AND r.user_id = ss.user_id
           WHERE ss.session_id = %s AND ss.status = 'reserved' AND ss.attendance = 'checked_in'
           ORDER BY r.score DESC NULLS LAST, u.username""",
        (session_id,),
    )

    if request.method == "POST":
        # a cancelled session has no results
        if s["status"] == "cancelled":
            flash("This session was cancelled.", "error")
            return redirect(url_for("results.scores", session_id=session_id))

        # the Delete button of one row (D from sql/crud/results.sql)
        delete_id = request.form.get("delete_user", type=int)
        if delete_id is not None:
            try:
                execute("DELETE FROM session_results WHERE session_id = %s AND user_id = %s",
                        (session_id, delete_id))
            except errors.RaiseException:     # the trigger: session is finalized (NFR-09)
                flash("This session is finalized, so its scores can't be changed.", "error")
            else:
                flash("Score deleted.", "success")
            return redirect(url_for("results.scores", session_id=session_id))

        # read and check every score first (NFR-05: check on the server)
        new_scores = {}
        for p in players:
            raw = request.form.get(f"score_{p['user_id']}", "").strip()
            if raw == "":
                continue                      # left empty: not entered yet
            if not (raw.isascii() and raw.isdigit()) or int(raw) > 1_000_000:
                flash(f"Score for {p['username']} must be a whole number from 0 to 1,000,000.", "error")
                return redirect(url_for("results.scores", session_id=session_id))
            new_scores[p["user_id"]] = int(raw)

        conn = get_db()
        try:
            with conn, conn.cursor() as cur:     # all scores are saved together, or none
                for user_id, score in new_scores.items():
                    # CRUD upsert from sql/crud/results.sql
                    cur.execute(
                        """INSERT INTO session_results (session_id, user_id, score, updated_by)
                           SELECT seats.session_id, seats.user_id, %s, %s
                           FROM session_seats seats
                           WHERE seats.session_id = %s AND seats.user_id = %s
                             AND seats.status = 'reserved' AND seats.attendance = 'checked_in'
                           ON CONFLICT (session_id, user_id)
                           DO UPDATE SET score = EXCLUDED.score, updated_by = EXCLUDED.updated_by,
                                         updated_at = CURRENT_TIMESTAMP""",
                        (score, g.user["user_id"], session_id, user_id),
                    )
        except errors.RaiseException:            # the trigger: session is finalized (NFR-09)
            flash("This session is finalized, so its scores can't be changed.", "error")
        else:
            flash(f"Saved {len(new_scores)} score(s).", "success")
        return redirect(url_for("results.scores", session_id=session_id))

    return render_template("results/scores.html", s=s, players=players)


# ---------- finalize: ranks, winner, points, lock (FR-18, NFR-09)

@bp.route("/sessions/<int:session_id>/finalize", methods=["POST"])
@login_required
def finalize(session_id):
    s = _get_session_or_404(session_id)
    if s["host_id"] != g.user["user_id"]:       # only the host
        abort(403)

    conn = get_db()
    try:
        with conn, conn.cursor() as cur:         # one transaction: if any step fails, nothing is saved
            # every checked-in player needs a score, and there must be at least one player
            cur.execute(
                """SELECT COUNT(*) AS players, COUNT(r.user_id) AS scored
                   FROM session_seats ss
                   LEFT JOIN session_results r ON r.session_id = ss.session_id AND r.user_id = ss.user_id
                   WHERE ss.session_id = %s AND ss.status = 'reserved' AND ss.attendance = 'checked_in'""",
                (session_id,),
            )
            c = cur.fetchone()
            if c["players"] == 0:
                raise ValueError("A session without players can't be finalized.")
            if c["scored"] < c["players"]:
                raise ValueError("Enter a score for every player first.")

            # ranks; winner and points follow from them (view session_points)
            cur.execute(
                """WITH ranked AS (
                       SELECT sr.session_id, sr.user_id,
                              RANK() OVER (ORDER BY sr.score DESC) AS player_rank
                       FROM session_results sr
                       WHERE sr.session_id = %s
                   )
                   UPDATE session_results r
                   SET final_rank = ranked.player_rank
                   FROM ranked
                   WHERE r.session_id = ranked.session_id AND r.user_id = ranked.user_id""",
                (session_id,),
            )

            # lock it (Sudenaz's helper); False = already finalized or cancelled
            if not mark_session_finalized(cur, session_id, g.user["user_id"]):
                raise ValueError("This session can't be finalized (it is already finalized or cancelled).")
    except ValueError as e:
        flash(str(e), "error")
    except errors.RaiseException:              # the trigger: already finalized (NFR-09)
        flash("This session is already finalized.", "error")
    else:
        flash("Results are final. The leaderboard is updated.", "success")
    return redirect(url_for("results.scores", session_id=session_id))


#---
# ---------- report a player (FR-20) 

@bp.route("/nights/<int:night_id>/report", methods=["GET", "POST"])
@login_required
def report_player(night_id):
    me = g.user["user_id"]
    night = query("SELECT night_id, status, starts_at FROM game_nights WHERE night_id = %s",
                  (night_id,), one=True)
    if night is None:
        abort(404)

    # only someone who took part in the night can report (403 otherwise)
    if query("SELECT 1 FROM night_participants WHERE night_id = %s AND user_id = %s",
             (night_id, me), one=True) is None:
        abort(403)

    # a player can only be reported once the night has started
    if night["status"] not in ("ongoing", "completed"):
        abort(403)

    # the other participants of this night, for the dropdown
    others = query(
        """SELECT u.user_id, u.username
           FROM night_participants np
           JOIN users u ON u.user_id = np.user_id
           WHERE np.night_id = %s AND np.user_id <> %s
           ORDER BY u.username""",
        (night_id, me),
    )

    form = request.form.to_dict() if request.method == "POST" else {}
    errs = {}

    if request.method == "POST":
        reported = request.form.get("reported_id", type=int)
        reason = form.get("reason", "")
        description = form.get("description", "").strip()

        # server-side checks (NFR-05), shown next to each field (NFR-06)
        if reported not in [o["user_id"] for o in others]:
            errs["reported_id"] = "Choose a player from this night."
        if reason not in REASONS:
            errs["reason"] = "Choose a reason."
        if not 10 <= len(description) <= 1000:
            errs["description"] = "Describe what happened (10–1000 characters)."

        if not errs:
            try:
                # the CRUD insert, both players must be participants of the night
                row = execute(
                    """INSERT INTO player_reports (night_id, reporter_id, reported_id, reason, description)
                       SELECT %s, %s, %s, %s, %s
                       WHERE EXISTS (SELECT 1 FROM night_participants WHERE night_id = %s AND user_id = %s)
                         AND EXISTS (SELECT 1 FROM night_participants WHERE night_id = %s AND user_id = %s)
                       RETURNING report_id""",
                    (night_id, me, reported, reason, description,
                     night_id, me, night_id, reported),
                )
            except errors.UniqueViolation:       # player_reports_once_uq
                errs["reported_id"] = "You already reported this player for this night."
            else:
                if row is None:
                    flash("Both players must be part of this night.", "error")
                else:
                    flash("Thank you. An admin will review your report.", "success")
                    return redirect(url_for("results.report_player", night_id=night_id))

    return render_template("results/report.html", night=night, others=others,
                           reasons=REASONS, form=form, errs=errs)

#---

# ---------- admin: reports (FR-20, NFR-02)

def _require_admin():
    # reports are only for admins (NFR-02); anyone else gets 403
    if g.user["role"] != "admin":
        abort(403)


@bp.route("/admin/reports")
@login_required
def admin_reports():
    _require_admin()
    status = request.args.get("status", "open")     # the default tab
    if status not in STATUSES and status != "all":
        status = "open"

    reports = query(
        """SELECT pr.report_id, pr.night_id, pr.reason, pr.status, pr.created_at,
                  rep.username AS reporter, red.username AS reported
           FROM player_reports pr
           JOIN users rep ON rep.user_id = pr.reporter_id
           JOIN users red ON red.user_id = pr.reported_id
           WHERE %(status)s = 'all' OR pr.status = %(status)s
           ORDER BY pr.created_at DESC""",
        {"status": status},
    )
    # how many reports are in each status, for the filter buttons
    counts = {r["status"]: r["n"] for r in query(
        "SELECT status, COUNT(*) AS n FROM player_reports GROUP BY status")}

    return render_template("results/admin_reports.html", reports=reports, status=status,
                           counts=counts, statuses=STATUSES)



@bp.route("/admin/problem-players")
@login_required
def admin_problem_players():
    """Q-09: players with repeated reports or a high no-show rate (FR-20). Admins only."""
    _require_admin()
    # Q-09 as a subquery, plus each player's account status (suspended profiles can't be opened)
    rows = query(f"""SELECT q09.*, u.account_status
                     FROM ({Q09_PROBLEM_PLAYERS}) q09
                     JOIN users u ON u.user_id = q09.user_id
                     ORDER BY q09.reports DESC, q09.no_show_pct DESC NULLS LAST""", None)
    return render_template("results/admin_problem_players.html", rows=rows)


@bp.route("/admin/reports/<int:report_id>", methods=["GET", "POST"])
@login_required
def admin_report(report_id):
    _require_admin()
    report = query(
        """SELECT pr.*, rep.username AS reporter, red.username AS reported,
                  adm.username AS reviewer,
                  (SELECT COUNT(*) FROM player_reports x
                   WHERE x.reported_id = pr.reported_id) AS reports_against
           FROM player_reports pr
           JOIN users rep      ON rep.user_id = pr.reporter_id
           JOIN users red      ON red.user_id = pr.reported_id
           LEFT JOIN users adm ON adm.user_id = pr.reviewed_by
           WHERE pr.report_id = %s""",
        (report_id,), one=True,
    )
    if report is None:
        abort(404)

    errs = {}
    if request.method == "POST":
        status = request.form.get("status", "")
        action = request.form.get("action_taken") or None
        note = request.form.get("admin_note", "").strip() or None
        
        if status not in STATUSES:
            errs["status"] = "Choose a status."
        elif status in ("open", "reviewing"):
            action = None                 # not decided yet, so no action
        elif status == "dismissed":
            action = "none"               # dismissed means no action
        elif action not in ACTIONS:       # resolved: the admin must choose one
            errs["action_taken"] = "Choose an action to resolve the report."

        if not errs:
            conn = get_db()
            with conn, conn.cursor() as cur:     # one transaction: the report and the account change together
                # resolved_at is set only when the report is closed, and cleared if it's reopened
                # (the table's CHECK: closed status <=> resolved_at is filled)
                cur.execute(
                    """UPDATE player_reports
                       SET status = %(status)s,
                           action_taken = %(action)s,
                           admin_note = %(note)s,
                           reviewed_by = %(me)s,
                           resolved_at = CASE WHEN %(status)s IN ('resolved', 'dismissed')
                                              THEN COALESCE(resolved_at, CURRENT_TIMESTAMP) END
                       WHERE report_id = %(id)s""",
                    {"status": status, "action": action, "note": note,
                     "me": g.user["user_id"], "id": report_id},
                )
                # the decision is applied to the account too, admins can't be suspended this way
                if status == "resolved" and action in ("suspension", "removal"):
                    new_status = "suspended" if action == "suspension" else "removed"
                    cur.execute(
                        "UPDATE users SET account_status = %s WHERE user_id = %s AND role <> 'admin'",
                        (new_status, report["reported_id"]),
                    )
                    if cur.rowcount:      # the account really changed (not an admin)
                        # take them out of upcoming nights, the same way "Leave night" does
                        cur.execute(
                            """SELECT p.night_id FROM night_participants p
                               JOIN game_nights n ON n.night_id = p.night_id
                               WHERE p.user_id = %s AND p.status = 'joined' AND n.status = 'scheduled'""",
                            (report["reported_id"],),
                        )
                        nights = [row["night_id"] for row in cur.fetchall()]
                        for night_id in nights:
                            cur.execute(LEAVE_NIGHT_SQL, {"night_id": night_id, "user_id": report["reported_id"]})
                        flash(f"{report['reported']} is now {new_status} and left {len(nights)} upcoming night(s).", "success")
            flash("Report updated.", "success")
            return redirect(url_for("results.admin_report", report_id=report_id))

    return render_template("results/admin_report.html", r=report, errs=errs,
                           statuses=STATUSES, actions=ACTIONS)