"""SQLite connection, tables and demo data for FavorLink."""
import sqlite3
from pathlib import Path

from werkzeug.security import generate_password_hash

DB_PATH = Path(__file__).parent / "favorlink.db"

STARTER_CREDITS = 5
DEMO_PASSWORD = "Demo@1234"  # demo accounts only; meets the password policy

FAVOR_CATEGORIES = [
    "Moving & Lifting", "Tech Help", "Errands & Shopping", "Home Repair",
    "Cooking & Food", "Rides & Pickups", "Care & Company",
]
SESSION_CATEGORIES = [
    "Coding & Tech Skills", "Languages", "Academics", "Career & Business",
    "Creative & Design", "Life Skills",
]
CATEGORIES = FAVOR_CATEGORIES + SESSION_CATEGORIES + ["Other"]

# Favors are priced by effort
FAVOR_TIERS = {
    1: "Quick favor (under 30 min)",
    2: "Small favor (about 1 hour)",
    3: "Medium favor (2–3 hours)",
    4: "Big favor (half a day)",
    5: "Huge favor (full day / skilled work)",
}
# Learning sessions are priced by length
SESSION_CREDITS = {15: 1, 30: 2, 45: 3, 60: 4}


def get_connection():
    conn = sqlite3.connect(DB_PATH, timeout=10, isolation_level=None, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    location TEXT,
    bio TEXT,
    credits INTEGER NOT NULL DEFAULT 0 CHECK (credits >= 0),
    email_verified INTEGER NOT NULL DEFAULT 0,
    failed_logins INTEGER NOT NULL DEFAULT 0,
    locked_until INTEGER NOT NULL DEFAULT 0,
    last_login_at INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS email_codes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL,
    purpose TEXT NOT NULL CHECK (purpose IN ('verify', 'reset')),
    code_hash TEXT NOT NULL,
    expires_at INTEGER NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    used INTEGER NOT NULL DEFAULT 0,
    created_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS security_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    email TEXT,
    event TEXT NOT NULL,
    created_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_codes_email ON email_codes(email, purpose);
CREATE INDEX IF NOT EXISTS idx_events_email ON security_events(email, created_at);
CREATE TABLE IF NOT EXISTS skills (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    skill_name TEXT NOT NULL,
    skill_type TEXT NOT NULL CHECK (skill_type IN ('offered', 'wanted')),
    proficiency TEXT,
    UNIQUE (user_id, skill_name, skill_type)
);
CREATE TABLE IF NOT EXISTS listings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    kind TEXT NOT NULL DEFAULT 'favor' CHECK (kind IN ('favor', 'session')),
    title TEXT NOT NULL,
    description TEXT,
    category TEXT NOT NULL,
    listing_type TEXT NOT NULL CHECK (listing_type IN ('offer', 'request')),
    credit_cost INTEGER NOT NULL CHECK (credit_cost BETWEEN 1 AND 5),
    duration_min INTEGER,
    mode TEXT,
    needed_by TEXT,
    urgent INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'closed')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS exchanges (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    listing_id INTEGER NOT NULL REFERENCES listings(id),
    requester_id INTEGER NOT NULL REFERENCES users(id),
    provider_id INTEGER NOT NULL REFERENCES users(id),
    agreed_credits INTEGER NOT NULL CHECK (agreed_credits > 0),
    message TEXT,
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'accepted', 'completed', 'rejected', 'cancelled')),
    requester_confirmed INTEGER NOT NULL DEFAULT 0,
    provider_confirmed INTEGER NOT NULL DEFAULT 0,
    session_code TEXT,
    takeaway TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CHECK (requester_id != provider_id)
);
CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    exchange_id INTEGER REFERENCES exchanges(id),
    user_id INTEGER NOT NULL REFERENCES users(id),
    amount INTEGER NOT NULL,
    transaction_type TEXT NOT NULL
        CHECK (transaction_type IN ('starter_bonus', 'reserve', 'earn', 'refund')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    exchange_id INTEGER NOT NULL REFERENCES exchanges(id),
    reviewer_id INTEGER NOT NULL REFERENCES users(id),
    reviewed_user_id INTEGER NOT NULL REFERENCES users(id),
    rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    comment TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (exchange_id, reviewer_id)
);
"""


MIGRATIONS = {  # columns added after the first version; added automatically to older databases
    "users": {"email_verified": "INTEGER NOT NULL DEFAULT 1", "failed_logins": "INTEGER NOT NULL DEFAULT 0",
              "locked_until": "INTEGER NOT NULL DEFAULT 0", "last_login_at": "INTEGER"},
    "listings": {"kind": "TEXT NOT NULL DEFAULT 'favor'", "duration_min": "INTEGER", "mode": "TEXT",
                 "needed_by": "TEXT", "urgent": "INTEGER NOT NULL DEFAULT 0"},
    "exchanges": {"session_code": "TEXT", "takeaway": "TEXT"},
}


def _migrate(conn):
    for table, cols in MIGRATIONS.items():
        have = {r["name"] for r in conn.execute(f"PRAGMA table_info({table})")}
        for col, decl in cols.items():
            if have and col not in have:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {decl}")


def create_tables():
    conn = get_connection()
    conn.executescript(SCHEMA.split("CREATE INDEX")[0])  # tables first
    _migrate(conn)
    conn.executescript(SCHEMA)  # then indexes and any missing tables
    conn.close()


def _add_user(conn, name, email, location, bio, offered, wanted):
    uid = conn.execute(
        "INSERT INTO users (name, email, password_hash, location, bio, credits, email_verified) VALUES (?,?,?,?,?,?,1)",
        (name, email, generate_password_hash(DEMO_PASSWORD), location, bio, STARTER_CREDITS),
    ).lastrowid
    conn.execute("INSERT INTO transactions (user_id, amount, transaction_type) VALUES (?,?, 'starter_bonus')",
                 (uid, STARTER_CREDITS))
    for s in offered:
        conn.execute("INSERT INTO skills (user_id, skill_name, skill_type) VALUES (?,?, 'offered')", (uid, s))
    for s in wanted:
        conn.execute("INSERT INTO skills (user_id, skill_name, skill_type) VALUES (?,?, 'wanted')", (uid, s))
    return uid


def _favor(conn, uid, title, desc, cat, ltype, cost, needed_by="", urgent=0):
    conn.execute("INSERT INTO listings (user_id, kind, title, description, category, listing_type, credit_cost, "
                 "needed_by, urgent) VALUES (?, 'favor', ?,?,?,?,?,?,?)",
                 (uid, title, desc, cat, ltype, cost, needed_by, urgent))


def _session(conn, uid, title, desc, cat, ltype, minutes, mode="Online"):
    conn.execute("INSERT INTO listings (user_id, kind, title, description, category, listing_type, credit_cost, "
                 "duration_min, mode) VALUES (?, 'session', ?,?,?,?,?,?,?)",
                 (uid, title, desc, cat, ltype, SESSION_CREDITS[minutes], minutes, mode))


def _done(conn, listing_title, requester, provider, rating, comment, takeaway=None):
    """A finished exchange with a correct ledger, so ratings, badges and passports have history."""
    lid, credits, kind = conn.execute("SELECT id, credit_cost, kind FROM listings WHERE title = ?",
                                      (listing_title,)).fetchone()
    eid = conn.execute(
        "INSERT INTO exchanges (listing_id, requester_id, provider_id, agreed_credits, status, "
        "requester_confirmed, provider_confirmed, session_code, takeaway) "
        "VALUES (?,?,?,?, 'completed', 1, 1, ?, ?)",
        (lid, requester, provider, credits, "0000" if kind == "session" else None, takeaway)).lastrowid
    for uid, amt, t in [(requester, -credits, "reserve"), (provider, credits, "earn")]:
        conn.execute("UPDATE users SET credits = credits + ? WHERE id = ?", (amt, uid))
        conn.execute("INSERT INTO transactions (exchange_id, user_id, amount, transaction_type) VALUES (?,?,?,?)",
                     (eid, uid, amt, t))
    conn.execute("INSERT INTO reviews (exchange_id, reviewer_id, reviewed_user_id, rating, comment) VALUES (?,?,?,?,?)",
                 (eid, requester, provider, rating, comment))


def seed_demo_data():
    """Demo users (password for all: Demo@1234) so the app is never empty for judges."""
    conn = get_connection()
    if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] > 0:
        conn.close()
        return
    conn.execute("BEGIN")
    ali = _add_user(conn, "Ali", "ali@demo.com", "Bahawalpur", "CS student. I teach Python and fix laptops.",
                    ["Python", "Laptop repair"], ["Moving help"])
    ahmed = _add_user(conn, "Ahmed", "ahmed@demo.com", "Bahawalpur", "Commerce student, learning to code.",
                      ["Accounting", "Moving furniture"], ["Python"])
    sana = _add_user(conn, "Sana", "sana@demo.com", "Lahore", "Graphic designer and English tutor.",
                     ["Graphic design", "English"], ["Cooking"])
    hamza = _add_user(conn, "Hamza", "hamza@demo.com", "Bahawalpur", "Happy to lift heavy things!",
                      ["Moving furniture", "Bike rides"], ["English"])
    fatima = _add_user(conn, "Fatima", "fatima@demo.com", "Lahore", "Home chef and baker.",
                       ["Cooking", "Baking"], ["Graphic design"])

    # learning sessions
    _session(conn, ali, "Python basics in 30 minutes",
             "Variables, loops and functions with a tiny project you finish in the session.",
             "Coding & Tech Skills", "offer", 30)
    _session(conn, sana, "Spoken English for interviews",
             "Practice common interview questions and get feedback on your answers.", "Languages", "offer", 30)
    _session(conn, sana, "Canva basics: make a poster",
             "Learn layout, fonts and colours by making one poster together.", "Creative & Design", "offer", 45)
    _session(conn, fatima, "Learn to make perfect chapati",
             "Dough, resting and cooking on tawa. Video call from your kitchen.", "Life Skills", "offer", 15)
    _session(conn, ahmed, "Excel for your first budget",
             "Simple formulas, SUM and a monthly budget sheet.", "Career & Business", "offer", 30)
    _session(conn, hamza, "Want to learn CV writing",
             "Need someone to show me how to write a good one-page CV.", "Career & Business", "request", 30)
    # favors
    _favor(conn, ali, "Fix slow laptops & install Windows",
           "Clean up a slow laptop, remove viruses or install Windows/Office.", "Tech Help", "offer", 2)
    _favor(conn, hamza, "I can help you move furniture",
           "Strong arms available on weekends. Sofas, beds, shifting rooms.", "Moving & Lifting", "offer", 3)
    _favor(conn, fatima, "Home-cooked dish for a family event",
           "One dish (biryani, qorma) for up to 10 people. You bring ingredients.", "Cooking & Food", "offer", 3)
    _favor(conn, ali, "Need help moving a sofa and bed",
           "Shifting to a new room this Saturday. Need one strong person for 2 hours.",
           "Moving & Lifting", "request", 3, "This Saturday", 1)
    _favor(conn, sana, "Medicine pickup for my mother",
           "Pick up medicines from the pharmacy near Mall Road and drop home.",
           "Errands & Shopping", "request", 1, "Tomorrow", 1)

    # history: a few finished favors and verified sessions
    _done(conn, "Home-cooked dish for a family event", hamza, fatima, 5, "Delicious, everyone loved it!")
    _done(conn, "Canva basics: make a poster", fatima, sana, 5, "Very clear teacher.",
          "How to pick two fonts and use a grid so the poster looks clean.")
    _done(conn, "Spoken English for interviews", hamza, sana, 4, "Helpful practice.",
          "Answer 'tell me about yourself' in three parts: present, past, future.")
    # more neighbours, so the community map and live feed feel alive
    extra = {}
    for name, email, city, bio, off in [
        ("Zainab", "zainab@demo.com", "Bahawalpur", "Maths teacher.", ["Maths"]),
        ("Usman", "usman@demo.com", "Bahawalpur", "Fixes phones and laptops.", ["Phone repair"]),
        ("Hira", "hira@demo.com", "Bahawalpur", "Loves baking and Urdu poetry.", ["Baking"]),
        ("Bilal", "bilal@demo.com", "Multan", "Electrician.", ["Electrical repair"]),
        ("Maryam", "maryam@demo.com", "Bahawalpur", "Medical student, early riser.", ["Biology"]),
        ("Saad", "saad@demo.com", "Lahore", "Web developer.", ["Web design"]),
    ]:
        extra[name] = _add_user(conn, name, email, city, bio, off, [])
    _session(conn, extra["Zainab"], "Algebra made easy", "Linear equations step by step.", "Academics", "offer", 45)
    _favor(conn, extra["Usman"], "Phone screen & settings help", "Backups, storage clean-up, screen protector.",
           "Tech Help", "offer", 1)
    _session(conn, extra["Hira"], "Bake soft cupcakes", "Batter, oven timing and simple icing.", "Life Skills", "offer", 60)
    _favor(conn, extra["Bilal"], "Fix a ceiling fan", "Fan wobbling or not starting. Multan only.", "Home Repair", "offer", 2)
    _session(conn, extra["Maryam"], "Biology notes for FSc", "Cell biology summary and MCQ tricks.", "Academics", "offer", 30)
    _session(conn, extra["Saad"], "Build your first web page", "HTML and CSS basics, online.", "Coding & Tech Skills", "offer", 60)
    _done(conn, "Algebra made easy", extra["Maryam"], extra["Zainab"], 5, "So clear!",
          "How to move terms across the equals sign without mistakes.")
    _done(conn, "Phone screen & settings help", extra["Hira"], extra["Usman"], 5, "Phone is fast again.")
    _done(conn, "Bake soft cupcakes", extra["Zainab"], extra["Hira"], 4, "Yummy lesson.",
          "Room-temperature eggs and not over-mixing keep cupcakes soft.")
    _done(conn, "Fix a ceiling fan", sana, extra["Bilal"], 5, "Quick and safe.")
    _done(conn, "Biology notes for FSc", extra["Usman"], extra["Maryam"], 5, "Great notes.",
          "Mitochondria make ATP; the cell membrane controls what enters.")
    _done(conn, "Build your first web page", fatima, extra["Saad"], 4, "Patient teacher.",
          "A web page is HTML for structure and CSS for style.")
    conn.execute("COMMIT")
    conn.close()


def init_db():
    create_tables()
    seed_demo_data()


if __name__ == "__main__":
    init_db()
    print("FavorLink database created successfully!")
