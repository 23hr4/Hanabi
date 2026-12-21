"""Home page: what you see depends on who you are.

Guest  -> one way in: explore the game nights.
Member -> their upcoming joined nights, plus join or host.
Host / co-host -> the nights they run, then the nights they joined, plus create or join.
"""
from flask import Blueprint, g, render_template

from db import query

bp = Blueprint("main", __name__)

# upcoming = not finished yet; a night still running today counts too
_NIGHT_FIELDS = """n.night_id, n.title, n.starts_at, n.venue_name, n.capacity,
       (SELECT COUNT(*) FROM night_participants p
        WHERE p.night_id = n.night_id AND p.status = 'joined') AS joined"""


@bp.route("/")
def home():
    if not g.user:
        return render_template("home.html", can_host=False, hosted=[], joined=[])
    uid = g.user["user_id"]
    me = query("SELECT hosting_enabled AND account_status = 'active' AS can_host FROM users WHERE user_id = %s",
               (uid,), one=True)
    # nights I host or co-host
    hosted = query(
        f"""SELECT {_NIGHT_FIELDS},
                   CASE WHEN n.host_id = %(uid)s THEN 'Host' ELSE 'Co-host' END AS role
            FROM game_nights n
            WHERE n.status IN ('scheduled', 'ongoing') AND n.ends_at > now()
              AND (n.host_id = %(uid)s
                   OR EXISTS (SELECT 1 FROM co_hosts c WHERE c.night_id = n.night_id AND c.user_id = %(uid)s))
            ORDER BY n.starts_at
            LIMIT 4""",
        {"uid": uid},
    )
    # nights I joined as a player (the ones I host or co-host are listed above)
    joined = query(
        f"""SELECT {_NIGHT_FIELDS}
            FROM game_nights n
            JOIN night_participants me ON me.night_id = n.night_id AND me.user_id = %(uid)s AND me.status = 'joined'
            WHERE n.status IN ('scheduled', 'ongoing') AND n.ends_at > now()
              AND n.host_id <> %(uid)s
              AND NOT EXISTS (SELECT 1 FROM co_hosts c WHERE c.night_id = n.night_id AND c.user_id = %(uid)s)
            ORDER BY n.starts_at
            LIMIT 4""",
        {"uid": uid},
    )
    return render_template("home.html", can_host=bool(me and me["can_host"]), hosted=hosted, joined=joined)
