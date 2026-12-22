"""Sample data for game_nights and game_sessions. Owner: Sudenaz Hasret.

"""
import random
from datetime import date, datetime, timedelta

# The sample data is generated for a fixed day, so every computer gets the same rows on any day.
# At the end, seed.py moves every date by (real today - TODAY) days, so past nights are never
# left "scheduled" and upcoming nights stay in the future.
TODAY = datetime(2026, 12, 22)                                 # "now" for the sample data (midnight)
PAST_FROM = (TODAY - timedelta(days=730)).date()               # completed / cancelled nights: last two years
FUTURE_FROM = (TODAY + timedelta(days=1)).date()               # upcoming nights: from tomorrow
FUTURE_TO = (TODAY + timedelta(days=120)).date()               # ... to about four months ahead

N_COMPLETED, N_UPCOMING, N_CANCELLED = 1300, 100, 50   # more data for the speed tests (NFR)

# Istanbul districts and a few streets in each (venues are invented, not real businesses)
DISTRICTS = {
    "Kadıköy": ["Moda Caddesi", "Bahariye Caddesi", "Söğütlüçeşme Caddesi", "Kadife Sokak"],
    "Beşiktaş": ["Ihlamurdere Caddesi", "Barbaros Bulvarı", "Çırağan Caddesi"],
    "Şişli": ["Halaskargazi Caddesi", "Rumeli Caddesi", "Abide-i Hürriyet Caddesi"],
    "Beyoğlu": ["İstiklal Caddesi", "Kumbaracı Yokuşu", "Yeni Çarşı Caddesi"],
    "Üsküdar": ["Hakimiyeti Milliye Caddesi", "Selmanipak Caddesi"],
    "Sarıyer": ["Maslak Ayazağa Caddesi", "Büyükdere Caddesi"],
    "Ataşehir": ["Atatürk Mahallesi Bulvarı", "Ataşehir Bulvarı"],
    "Bakırköy": ["İstanbul Caddesi", "Ebuzziya Caddesi"],
    "Maltepe": ["Bağdat Caddesi", "Cevizli Yolu"],
    "Fatih": ["Fevzi Paşa Caddesi", "Ordu Caddesi"],
}
CAFE_NAMES = ["Zar & Kart", "Piyon Kafe", "Hamle Oyun Evi", "Masa Başı", "Kule Kafe",
              "Joker Oyun Kafe", "Altıgen", "Meeple Durağı", "Sıra Sende", "Oyun Atölyesi"]
TITLES = ["Strategy Saturday", "Friday Board Game Night", "Casual Games & Tea", "Party Games Night",
          "Euro Games Evening", "Cooperative Games Night", "Beginners Welcome", "Long Games Marathon",
          "Card Games Night", "Family Games Afternoon", "After-Work Board Games", "Weekend Game Jam"]
DESCRIPTIONS = [None, None,
                "Bring a friend; we'll teach every game.",
                "Snacks provided. Please arrive on time for the first session.",
                "Mostly medium-weight euro games, some light fillers between sessions.",
                "Relaxed night, new players are very welcome."]
LEVELS = ["beginner", "intermediate", "expert"]


def _age_on(birth, day):
    return day.year - birth.year - ((day.month, day.day) < (birth.month, birth.day))


def _random_day(start, end):
    return start + timedelta(days=random.randint(0, (end - start).days))


def _start_time(day):
    """Weekend nights can start in the afternoon, weekday nights start in the evening."""
    hour = random.choice([13, 14, 15, 17, 18, 19]) if day.weekday() >= 5 else random.choice([18, 19, 20])
    return datetime(day.year, day.month, day.day, hour, random.choice([0, 30]))


def _conditions(host, day):
    """Most nights are open to all. Restrictions are chosen so the host still qualifies."""
    min_age = max_age = gender = min_exp = None
    r = random.random()
    host_age = _age_on(host["birth_date"], day)
    if r < 0.10 and host_age >= 21:
        min_age = 21
    elif r < 0.15 and host_age <= 35:
        min_age, max_age = 18, 35
    if random.random() < 0.08 and host["gender"] in ("female", "male"):
        gender = host["gender"]
    if random.random() < 0.10:
        min_exp = random.choice(LEVELS[: LEVELS.index(host["experience_level"]) + 1])
    return min_age, max_age, gender, min_exp


def seed_nights(cur):
    cur.execute(
        """SELECT user_id, full_name, birth_date, gender, experience_level
           FROM users
           WHERE hosting_enabled AND account_status = 'active'
           ORDER BY user_id"""
    )
    hosts = cur.fetchall()
    if not hosts:
        raise RuntimeError("seed_nights: no hosting-enabled users yet (users seed must run first)")

    plan = ([("completed", _random_day(PAST_FROM, (TODAY - timedelta(days=3)).date())) for _ in range(N_COMPLETED)]
            + [("scheduled", _random_day(FUTURE_FROM, FUTURE_TO)) for _ in range(N_UPCOMING)]
            + [("cancelled", _random_day(PAST_FROM, FUTURE_TO)) for _ in range(N_CANCELLED)])
    plan.sort(key=lambda p: p[1])  # night_id follows the date, easier to read in pgAdmin

    for status, day in plan:
        host = random.choice(hosts)
        district = random.choice(list(DISTRICTS))
        street = random.choice(DISTRICTS[district])
        if random.random() < 0.7:
            venue = f"{random.choice(CAFE_NAMES)} {district}"
            address = f"{street} No:{random.randint(1, 180)}, {district}"
            capacity = random.randint(8, 30)
        else:  # a host's home: smaller nights
            venue = f"{host['full_name'].split()[0]}'s place"
            address = f"{street} No:{random.randint(1, 180)} D:{random.randint(1, 20)}, {district}"
            capacity = random.randint(4, 10)
        starts = _start_time(day)
        ends = starts + timedelta(hours=random.choice([3, 4, 4, 5, 6]))
        created = min(starts - timedelta(days=random.randint(3, 30)), TODAY - timedelta(days=1))
        min_age, max_age, gender, min_exp = _conditions(host, day)

        cur.execute(
            """INSERT INTO game_nights (host_id, title, description, venue_name, address, city,
                                        starts_at, ends_at, capacity, min_age, max_age,
                                        gender_restriction, min_experience, status, created_at)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
            (host["user_id"], random.choice(TITLES), random.choice(DESCRIPTIONS), venue, address,
             "Istanbul", starts, ends, capacity, min_age, max_age, gender, min_exp, status, created),
        )
    print(f"      {len(plan)} game nights ({N_COMPLETED} completed, {N_UPCOMING} upcoming, {N_CANCELLED} cancelled)")


def seed_sessions(cur):
    cur.execute("SELECT night_id, host_id, starts_at, ends_at, capacity, status FROM game_nights ORDER BY night_id")
    nights = cur.fetchall()

    # Past sessions stay 'planned' here: Zeynep's results seed finalizes the
    # played ones, and close_past_sessions() cancels the ones nobody played.
    cur.execute("SELECT to_regclass('public.co_hosts') IS NOT NULL AS ok")
    if cur.fetchone()["ok"]:
        cur.execute(
            """SELECT n.night_id, og.owned_game_id, og.owner_id,
                      g.min_players, g.max_players, g.avg_play_time_min
               FROM game_nights n
               JOIN owned_games og ON og.is_active
                                  AND (og.owner_id = n.host_id
                                       OR EXISTS (SELECT 1 FROM co_hosts ch
                                                  WHERE ch.night_id = n.night_id
                                                    AND ch.user_id = og.owner_id
                                                    AND ch.brings_games))
               JOIN games g ON g.game_id = og.game_id
               ORDER BY n.night_id, og.owned_game_id"""
        )
    else:
        print("      (co_hosts table not there yet: sessions use the host's games only)")
        cur.execute(
            """SELECT n.night_id, og.owned_game_id, og.owner_id,
                      g.min_players, g.max_players, g.avg_play_time_min
               FROM game_nights n
               JOIN owned_games og ON og.is_active AND og.owner_id = n.host_id
               JOIN games g ON g.game_id = og.game_id
               ORDER BY n.night_id, og.owned_game_id"""
        )
    copies = {}
    for row in cur.fetchall():
        copies.setdefault(row["night_id"], []).append(row)

    total = skipped = 0
    for night in nights:
        available = copies.get(night["night_id"], [])
        if not available:
            skipped += 1
            continue
        busy = {}  # owned_game_id -> list of (start, end): one physical copy can't be on two tables at once
        wanted, made = random.randint(2, 6), 0
        for _ in range(wanted * 4):  # a few tries: some picks clash or don't fit
            if made == wanted:
                break
            copy = random.choice(available)
            minutes = max(30, (copy["avg_play_time_min"] + 14) // 15 * 15)
            latest = night["ends_at"] - timedelta(minutes=minutes)
            if latest < night["starts_at"]:
                continue  # game is longer than the night
            slots = int((latest - night["starts_at"]).total_seconds() // 1800)
            start = night["starts_at"] + timedelta(minutes=30 * random.randint(0, slots))
            end = start + timedelta(minutes=minutes)
            if any(s < end and start < e for s, e in busy.get(copy["owned_game_id"], [])):
                continue
            busy.setdefault(copy["owned_game_id"], []).append((start, end))

            capacity = min(random.randint(copy["min_players"], copy["max_players"]), night["capacity"])
            if night["status"] == "cancelled":
                status = "cancelled"
            else:
                # past sessions stay 'planned'; Zeynep's results seed sets them
                # to 'finalized' (with finalized_at/by) when it writes their scores.
                status = "cancelled" if random.random() < 0.03 else "planned"
            cur.execute(
                """INSERT INTO game_sessions (night_id, owned_game_id, created_by, starts_at,
                                              est_end_at, capacity, status)
                   VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                (night["night_id"], copy["owned_game_id"], copy["owner_id"], start, end, capacity, status),
            )
            total += 1
            made += 1
    print(f"      {total} game sessions" + (f" ({skipped} nights had no games to play)" if skipped else ""))


def close_past_sessions(cur):
    """Runs after the seats are seeded: in completed nights, sessions where
    nobody checked in become 'cancelled', with the same function the "Complete night"
    button uses, so sample data and the app follow the same rule."""
    from routes.nights import cancel_empty_sessions
    print(f"      {cancel_empty_sessions(cur)} past sessions without checked-in players cancelled")
