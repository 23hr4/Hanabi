<p align="center">
  <img src="design%20example%20assets/readme/banner.png" alt="Hanabi – board game nights, lit up">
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
  <img src="design%20example%20assets/readme/home.png" width="49%" alt="Home page">
  <img src="design%20example%20assets/readme/catalog.png" width="49%" alt="Game catalog">
</p>

## The team

| | Member | Area | Tables |
|:-:|---|---|---|
| <img src="design%20example%20assets/readme/icon_sakura.svg" width="26"> | **Zehra Erdem** (leader) | Game catalog & libraries | categories, games, game_categories, owned_games |
| <img src="design%20example%20assets/readme/icon_dragonfly.svg" width="26"> | **Şevval Tüfekçi** | Accounts, profiles & host ratings | users, host_ratings |
| <img src="design%20example%20assets/readme/icon_fan.svg" width="26"> | **Sudenaz Hasret** | Game nights & sessions | game_nights, game_sessions |
| <img src="design%20example%20assets/readme/icon_star.svg" width="26"> | **Mahmut Kartal** | Participation, seats & check-in | night_participants, co_hosts, session_seats |
| <img src="design%20example%20assets/readme/icon_cloud.svg" width="26"> | **Zeynep Battal** | Scores, leaderboard & reports | session_results, player_reports |

## Setup (once)

1. Install **Python 3** (tick "Add python.exe to PATH") and **PostgreSQL** (remember the password you set; keep port 5432).
   On the PostgreSQL installer's **Locale** screen choose **English, United States**: with the default Turkish locale
   ("Turkish_Türkiye") the installer fails with "The database cluster initialisation failed".
2. In pgAdmin create an empty database called `hanabi`.
3. In the repo folder:
   ```
   python -m venv venv
   venv\Scripts\activate          (Mac/Linux: source venv/bin/activate)
   pip install -r requirements.txt
   copy .env.example .env         (then put your PostgreSQL password into .env)
   python init_db.py
   flask run
   ```
4. Open http://localhost:5000. If the Catalog page shows games, you're done.

If PowerShell says "running scripts is disabled", run the same commands in **cmd**.

## Every time you work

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

The current user (for now chosen from the temporary "log in as" menu in the top bar) is `g.user` in Python and templates, or `None`.
