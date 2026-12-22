<p align="center">
  <img src="docs/readme/banner.png" alt="Hanabi – board game nights, lit up">
</p>

<p align="center">
  <b>Board game community &amp; game night organizer</b><br>
  Members manage their game collections, host game nights, reserve seats in sessions<br>
  and record match results and stats.<br>
  <sub>BBF 302E Database Systems · Fall 2026 term project</sub>
</p>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/Python-3-3776AB?logo=python&logoColor=white">
  <img alt="Flask" src="https://img.shields.io/badge/Flask-3.1-000000?logo=flask&logoColor=white">
  <img alt="PostgreSQL" src="https://img.shields.io/badge/PostgreSQL-raw%20SQL-4169E1?logo=postgresql&logoColor=white">
  <img alt="Jinja" src="https://img.shields.io/badge/Jinja-templates-B41717?logo=jinja&logoColor=white">
  <img alt="No ORM" src="https://img.shields.io/badge/ORM-none-e5533a">
</p>

<p align="center">
  <img src="docs/readme/home.png" width="49%" alt="Home page">
  <img src="docs/readme/catalog.png" width="49%" alt="Game catalog">
</p>

## The team

| | Member | Area | Tables |
|:-:|---|---|---|
| <img src="docs/readme/icon_sakura.svg" width="26"> | **Zehra Erdem** (leader) | Game catalog & libraries | categories, games, game_categories, owned_games |
| <img src="docs/readme/icon_dragonfly.svg" width="26"> | **Şevval Tüfekçi** | Accounts, profiles & host ratings | users, host_ratings |
| <img src="docs/readme/icon_fan.svg" width="26"> | **Sudenaz Hasret** | Game nights & sessions | game_nights, game_sessions |
| <img src="docs/readme/icon_star.svg" width="26"> | **Mahmut Kartal** | Participation, seats & check-in | night_participants, co_hosts, session_seats |
| <img src="docs/readme/icon_cloud.svg" width="26"> | **Zeynep Battal** | Scores, leaderboard & reports | session_results, player_reports |

## Running Hanabi from a fresh clone

**You need:** Python 3.10 or newer, PostgreSQL 14 or newer (with pgAdmin or `psql`), and Git.

1. **Install PostgreSQL** and remember the password you choose for the `postgres` user (keep port 5432).
   On Windows, choose **English, United States** on the installer's **Locale** screen: with the Turkish locale
   ("Turkish_Türkiye") the installer stops with "The database cluster initialisation failed".
2. **Create an empty database** called `hanabi` (pgAdmin: Databases → Create → Database, or `createdb -U postgres hanabi`).
3. **Get the code and install the packages:**
   ```
   git clone https://github.com/23hr4/Hanabi.git
   cd Hanabi
   python -m venv venv
   venv\Scripts\activate            (Mac/Linux: source venv/bin/activate)
   pip install -r requirements.txt
   ```
4. **Configure the connection:** copy `.env.example` to `.env` (`copy` on Windows, `cp` on Mac/Linux) and set
   `DB_PASSWORD` to your PostgreSQL password. Change the other values only if your database is not
   `hanabi` on `localhost:5432` as user `postgres`. `.env` is never committed.
5. **Build the database:** `python init_db.py`
   This drops everything in the `hanabi` database, creates the 13 tables from `sql/schema/` (with their
   constraints, indexes, triggers, the `point_weight()` function and the `session_points` view) and fills them
   with sample data from `seed/`. It takes about 10–30 seconds. The data is the same on every computer and on
   every day: it is generated with a fixed random seed for a fixed day (22 December 2026), then every date is
   moved to today, so past nights are in the past and upcoming nights in the coming weeks.
   Run it again any time to start from scratch (and on the morning of a demo, so the upcoming nights are fresh).
6. **Start the app:** `flask run`, then open http://localhost:5000.
   `FLASK_DEBUG=0` in `.env` shows Hanabi's own error pages; set it to `1` only while coding.

If PowerShell says "running scripts is disabled", run the same commands in **cmd**.

### Accounts to log in with

Every sample account has the password **`hanabi123`**.

| Log in as | Role | Can do |
|---|---|---|
| `zehra`, `sevval`, `sudenaz`, `mahmut`, `zeynep` (or `<name>@hanabi.test`) | admin, host | everything: admin game catalog, player reports, hosting nights |
| `gulozgedumanli` | member, host | hosts upcoming nights 1394, 1401, 1436; keeps a game library; no admin pages |
| `mumtaze.akar` | member, co-host | co-host of night 1350 (host `fennicetin`): manages sessions and check-in there, but can't finalize or delete the night |
| `colpan.duran` | member | join nights, reserve seats, rate hosts, report players (hosting turned off) |
| any other sample user, e.g. from the leaderboard or a night page | member | the same; members with hosting turned on can also host nights and keep a game library |

You can also register a new account at `/register`. Passwords are stored only as bcrypt hashes.

### What is in the sample data

1,005 users, 2,000 board games in 83 categories (from BoardGameGeek), 1,684 owned copies,
1,450 game nights with 5,732 sessions, 15,268 seat reservations, 13,157 results, 3,000 host ratings and 100 player reports.
The game catalog comes from `data/games.csv`, built by `scripts/build_games_csv.py` from the BoardGameGeek
dataset (Kaggle, republished by TidyTuesday 2022-01-25). Cover links use BoardGameGeek's 200 × 200 images where available.
Everything else is generated by `seed/` (Faker, `tr_TR`).

### Where to find the ten complex queries

| Query | Page |
|---|---|
| Q-01 leaderboard | `/leaderboard` |
| Q-02 top players of one game | a game's page, `/games/<id>` |
| Q-03 upcoming nights with open seats (filters) | `/nights` |
| Q-04 nights the logged-in member may join | `/nights?joinable=1` ("Eligible nights") |
| Q-05 my game history with totals | `/history` |
| Q-06 host rating summary | a host's profile, `/profile/<username>?tab=host` |
| Q-07 seat availability check | the night page, when reserving a seat |
| Q-08 trending games and categories (last 90 days) | `/games` |
| Q-09 problem players (admin) | `/admin/problem-players` |
| Q-10 attendance streaks | a profile, `/profile/<username>` |

Each query is a plain `.sql` file in `sql/queries/`, read by the route and run with parameters.

### If something goes wrong

| Message | Fix |
|---|---|
| `password authentication failed for user "postgres"` | `DB_PASSWORD` in `.env` is wrong. |
| `database "hanabi" does not exist` | Create the empty `hanabi` database (step 2). |
| `could not connect to server` / `Connection refused` | PostgreSQL is not running; start it (Windows: Services → postgresql). |
| `ModuleNotFoundError: No module named 'flask'` | Activate the virtual environment, then `pip install -r requirements.txt`. |

## Working on the code (team)

```
git checkout main
git pull
python init_db.py                       (rebuilds your database with everyone's latest tables + data)
git checkout -b <your-name>/<what>      e.g. sevval/users-table
... work, commit often ...
git push -u origin <branch>
```
Then open a **pull request** on GitHub into `main`. Zehra reviews and merges it.
Commit from your **own** GitHub account; never commit someone else's code for them.

## Where things go

```
app.py              starts the app, registers blueprints (shared)
db.py               database connection + query()/execute() helpers (shared)
init_db.py          drops everything, runs sql/schema/*.sql in order, then seed/seed.py (shared)
sql/schema/NN_x.sql one CREATE TABLE file per table; the number is the creation order
sql/crud/           your raw CRUD statements
sql/queries/        complex queries Q-01 … Q-10, one file each
seed/               sample data: your own <area>_seed.py + seed.py (runs every step in order)
routes/<area>.py    your Flask routes (one blueprint per member)
templates/<area>/   your HTML pages; they extend base.html
static/style.css    shared styles (from the Hanabi prototype, "ink" variant)
```

| Member | Schema files | Routes | Seed |
|---|---|---|---|
| Zehra | 02 categories, 03 games, 04 game_categories, 05 owned_games | catalog.py | catalog_seed.py |
| Şevval | 01 users, 12 host_ratings | users.py | users_seed.py |
| Sudenaz | 06 game_nights, 09 game_sessions | nights.py | nights_seed.py |
| Mahmut | 07 night_participants, 08 co_hosts, 10 session_seats | participation.py | participation_seed.py |
| Zeynep | 11 session_results, 13 player_reports | results.py | results_seed.py |

## Writing SQL (no ORM, no SQLite)

```python
from db import query, execute, get_db

# SELECT: list of dict rows (or one row with one=True)
games = query("SELECT * FROM games WHERE name ILIKE %s", (f"%{text}%",))
game = query("SELECT * FROM games WHERE game_id = %s", (game_id,), one=True)

# INSERT / UPDATE / DELETE: committed for you, rolled back on error
new = execute("INSERT INTO categories (name) VALUES (%s) RETURNING category_id", (name,))
```
**Always** pass user input as parameters (`%s` + tuple). Never build SQL with f-strings or `+`.

Several statements that must succeed or fail together (a transaction):
```python
conn = get_db()
with conn:                          # commits at the end, rolls back if anything fails
    with conn.cursor() as cur:
        cur.execute("SELECT capacity FROM game_nights WHERE night_id = %s FOR UPDATE", (night_id,))
        ...
        cur.execute("INSERT INTO night_participants (night_id, user_id) VALUES (%s, %s)", (night_id, uid))
```

## Adding your table and data

1. Add `sql/schema/NN_<table>.sql` with your `CREATE TABLE` (number from the table above).
2. Add `seed/<area>_seed.py` with a function like `def seed_users(cur): ...` that INSERTs rows.
3. Un-comment your line(s) in `STEPS` in `seed/seed.py`.
4. `python init_db.py` and check your table in pgAdmin.

The logged-in user is `g.user` in Python and templates (or `None` for guests). Put `@login_required` (from `routes.users`) under `@bp.route(...)` on pages that need a login.
