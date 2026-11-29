"""Sample data for users (and later host_ratings). Owner: Şevval Tüfekçi.

What seed_users() creates
* 5 admin demo accounts, one per team member: user_id 1..5.
* 200 members from Faker (Turkish names): ages 18-60, gender and experience
  roughly balanced, 45 of them with hosting_enabled (50 hosts in total).
* Every account has the password  hanabi123  stored only as a bcrypt hash.
  (The hash is computed once and reused, bc bcrypt is slow on purpose and
  hashing 205 times would make init_db.py take about a minute. The real /register
  page hashes each password with its own salt.)
* created_at is between June and November 2024, before the first game night,
  so nobody joins a night before their account exists.
* Everyone is 'active' and the streak columns stay 0; the streaks are filled in
  at the end of seeding, once nights and check-ins exist.

Faker and random are seeded in seed.py, so everyone gets the same 205 users.
"""
import random
from datetime import date, datetime, timedelta

import bcrypt
from faker import Faker

DEMO_PASSWORD = "hanabi123"
TODAY = date(2026, 12, 1)  # fixed
N_MEMBERS = 200
N_MEMBER_HOSTS = 45        # + 5 admins = 50 hosting_enabled users

# username, full name, gender
ADMINS = [
    ("zehra", "Fatuma Zehra Erdem", "female"),
    ("sevval", "Şevval Tüfekçi", "female"),
    ("sudenaz", "Sudenaz Hasret", "female"),
    ("mahmut", "Mahmut Kartal", "male"),
    ("zeynep", "Zeynep Battal", "female"),
]

BIOS = [
    "Always up for a strategy game that takes all evening.",
    "Party games and good snacks, that's my kind of night.",
    "New to board games, still learning the rules of everything.",
    "Euro games fan. Will trade wood for sheep.",
    "I bring the coffee, you bring the games.",
    "Co-op games only, I don't like making friends cry.",
    "Collector of small card games that fit in a pocket.",
    "Looking for a regular group on the Asian side.",
    "Competitive but friendly. Mostly friendly.",
    "Weekend player, weekday programmer.",
    "Trying to play every game in the top 100.",
    "Happy to teach rules to beginners.",
]

TR_TO_ASCII = str.maketrans("çğıöşüÇĞİÖŞÜâîû", "cgiosuCGIOSUaiu")


def _slug(text):
    """'Şükrü Öztürk' -> 'sukruozturk' (usernames and e-mails stay ASCII)."""
    return "".join(ch for ch in text.translate(TR_TO_ASCII).lower() if ch.isalnum())


def _birth_date(min_age=18, max_age=60):
    """A random birth date for someone who is min_age..max_age years old on TODAY."""
    oldest = TODAY.replace(year=TODAY.year - max_age - 1) + timedelta(days=1)
    youngest = TODAY.replace(year=TODAY.year - min_age)
    return oldest + timedelta(days=random.randint(0, (youngest - oldest).days))


def _created_at():
    start = datetime(2024, 6, 1, 9, 0)
    return start + timedelta(minutes=random.randint(0, 182 * 24 * 60))


INSERT_USER = """
    INSERT INTO users (email, password_hash, username, full_name, bio, birth_date, gender,
                       experience_level, role, hosting_enabled, created_at)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
"""


def seed_users(cur):
    fake = Faker("tr_TR")
    pw_hash = bcrypt.hashpw(DEMO_PASSWORD.encode(), bcrypt.gensalt()).decode()

    # 1) admin demo accounts (user_id 1..5)
    for username, full_name, gender in ADMINS:
        cur.execute(INSERT_USER, (
            f"{username}@hanabi.test", pw_hash, username, full_name,
            "Hanabi team member and admin.", _birth_date(20, 24), gender,
            "expert", "admin", True, datetime(2024, 6, 1, 9, 0),
        ))

    # 2) members
    host_numbers = set(random.sample(range(N_MEMBERS), N_MEMBER_HOSTS))
    used = {u for u, _, _ in ADMINS}
    for i in range(N_MEMBERS):
        gender = random.choices(["female", "male", "other"], weights=[48, 48, 4])[0]
        if gender == "female":
            first = fake.first_name_female()
        elif gender == "male":
            first = fake.first_name_male()
        else:
            first = fake.first_name()
        last = fake.last_name()

        base = _slug(first) + random.choice(["", ".", "_"]) + _slug(last)
        username = base[:40]
        while username in used:  # same name twice -> add a number
            username = f"{base[:40]}{random.randint(1, 99)}"
        used.add(username)

        cur.execute(INSERT_USER, (
            f"{username}@example.com", pw_hash, username, f"{first} {last}",
            random.choice(BIOS) if random.random() < 0.6 else None,
            _birth_date(), gender,
            random.choice(["beginner", "intermediate", "expert"]),
            "member", i in host_numbers, _created_at(),
        ))

    cur.execute("SELECT COUNT(*) AS n, COUNT(*) FILTER (WHERE hosting_enabled) AS hosts FROM users")
    row = cur.fetchone()
    print(f"      {row['n']} users ({row['hosts']} hosts), password for all: {DEMO_PASSWORD}")