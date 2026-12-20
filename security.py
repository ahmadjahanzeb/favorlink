"""Security rules for FavorLink: input validation, password policy, email codes,
login lockout, security event log and safe text output."""
import hashlib
import hmac
import re
import secrets
import time

from database import get_connection

# ---------------- settings ----------------
MAX_FAILED_LOGINS = 5            # wrong passwords before the account locks
LOCK_MINUTES = 15                # how long the lock lasts
CODE_TTL_MINUTES = 10            # an email code is valid for this long
CODE_MAX_ATTEMPTS = 5            # wrong guesses allowed per code
RESEND_COOLDOWN_SECONDS = 60     # wait between code emails
MAX_CODES_PER_HOUR = 5           # per email address, stops email spamming
SESSION_IDLE_MINUTES = 30        # auto log-out after inactivity

LIMITS = {"name": 50, "email": 120, "city": 50, "bio": 300, "title": 80, "description": 500,
          "message": 300, "comment": 300, "skill": 40, "takeaway": 300, "password": 128}

EMAIL_RE = re.compile(r"^[a-z0-9._%+-]{1,64}@[a-z0-9-]+(\.[a-z0-9-]+)*\.[a-z]{2,24}$")
NAME_RE = re.compile(r"^[A-Za-z\u0600-\u06FF][A-Za-z\u0600-\u06FF .'-]{1,49}$")
CITY_RE = re.compile(r"^[A-Za-z\u0600-\u06FF][A-Za-z\u0600-\u06FF .'-]{0,49}$")

DISPOSABLE_DOMAINS = {
    "mailinator.com", "10minutemail.com", "guerrillamail.com", "tempmail.com", "temp-mail.org",
    "yopmail.com", "trashmail.com", "getnada.com", "sharklasers.com", "dispostable.com",
    "throwawaymail.com", "maildrop.cc", "fakeinbox.com", "mintemail.com", "emailondeck.com",
}
COMMON_PASSWORDS = {
    "password", "password1", "password123", "123456", "12345678", "123456789", "qwerty", "qwerty123",
    "abc123", "111111", "iloveyou", "admin", "admin123", "welcome", "welcome1", "letmein", "pakistan",
    "pakistan123", "pass@123", "password@123", "p@ssw0rd", "qwerty@123", "abcd@1234", "test@123",
}


# ---------------- validation ----------------
def clean(text, field):
    """Trim, drop control characters and cut to the field's length limit."""
    text = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", str(text or "")).strip()
    return text[: LIMITS.get(field, 200)]


def normalize_email(email):
    return clean(email, "email").lower()


def validate_name(name):
    name = clean(name, "name")
    if not NAME_RE.match(name):
        return False, "Name must be 2–50 letters (spaces, dots, apostrophes and hyphens allowed)."
    return True, name


def validate_city(city):
    city = clean(city, "city")
    if city and not CITY_RE.match(city):
        return False, "City can only contain letters and spaces."
    return True, city


def validate_email(email):
    email = normalize_email(email)
    if not EMAIL_RE.match(email) or ".." in email:
        return False, "Please enter a valid email address, like name@gmail.com."
    if email.split("@")[1] in DISPOSABLE_DOMAINS:
        return False, "Temporary or disposable email addresses are not allowed."
    return True, email


def password_checks(password, name="", email=""):
    """The 4 password rules, as (rule, passed), for the live checklist."""
    p = password or ""
    return [
        ("At least 8 characters", len(p) >= 8),
        ("An uppercase letter (A–Z)", bool(re.search(r"[A-Z]", p))),
        ("A lowercase letter (a–z)", bool(re.search(r"[a-z]", p))),
        ("A symbol (like ! @ # $ %)", bool(re.search(r"[^A-Za-z0-9\s]", p))),
    ]


def password_strength(password, name="", email=""):
    """0–100 score + label for the strength meter."""
    checks = password_checks(password, name, email)
    passed = sum(ok for _, ok in checks)
    score = int(100 * passed / len(checks))
    if passed == 4 and len(password or "") >= 12:
        label = "Very strong 💪"
    elif passed == 4:
        label = "Strong ✅"
    elif passed == 3:
        label = "Almost there"
    elif passed == 2:
        label = "Weak"
    else:
        label = "Very weak"
    return score, label


# ---------------- friendly alerts: what's wrong + how to fix it ----------------
def password_problems(password):
    """Plain-language fixes for each rule the password doesn't meet yet."""
    p = password or ""
    tips = []
    if len(p) < 8:
        tips.append(f"Make it at least 8 characters long (you have {len(p)}).")
    if not re.search(r"[A-Z]", p):
        tips.append("Add a capital letter, for example **A**, **M** or **Z**.")
    if not re.search(r"[a-z]", p):
        tips.append("Add a small letter, for example **a**, **m** or **z**.")
    if not re.search(r"[^A-Za-z0-9\s]", p):
        tips.append("Add a symbol, for example **!  @  #  $  %**.")
    return tips


def name_problem(name):
    n = (name or "").strip()
    if not n:
        return None
    if re.search(r"\d", n):
        return "Your name can't contain numbers. Type it with letters only, for example **Ayesha Khan**."
    if len(n) < 2:
        return "Your name is too short. Type at least 2 letters."
    if not NAME_RE.match(n):
        return "Your name can only use letters and spaces (dots, hyphens and apostrophes are fine). Example: **Ayesha Khan**."
    return None


def email_problem(email):
    e = (email or "").strip().lower()
    if not e:
        return None
    if " " in e:
        return "Remove the spaces from your email. Example: **ayesha.khan@gmail.com**."
    if "@" not in e:
        return "Your email is missing the **@** sign. It should look like **name@gmail.com**."
    if e.count("@") > 1:
        return "Your email has more than one **@**. It should have exactly one, like **name@gmail.com**."
    local, domain = e.split("@")
    if not local:
        return "Type your name part before the **@**, like **ayesha**@gmail.com."
    if "." not in domain or domain.endswith(".") or domain.startswith("."):
        return "Your email needs a full ending after the @, like **@gmail.com** or **@yahoo.com**."
    if domain in DISPOSABLE_DOMAINS:
        return "Temporary email addresses aren't allowed. Please use Gmail, Yahoo, Outlook or your university email."
    if not EMAIL_RE.match(e) or ".." in e:
        return "That email doesn't look right. Check for typos. It should look like **name@gmail.com**."
    return None


def city_problem(city):
    c = (city or "").strip()
    if c and not CITY_RE.match(c):
        return "City can only contain letters and spaces, for example **Bahawalpur**."
    return None


def validate_password(password, name="", email=""):
    if len(password or "") > LIMITS["password"]:
        return False, "Password is too long (max 128 characters)."
    tips = password_problems(password)
    if tips:
        return False, "Your password needs a small fix: " + " ".join(t.replace("**", "") for t in tips)
    return True, password


# ---------------- safe output ----------------
_MD_SPECIAL = re.compile(r"([\\`*_{}\[\]()#+\-.!|>~<$])")


def safe(text):
    """Escape user text before showing it with st.markdown, so nobody can inject
    links, images, HTML or formatting into other people's screens."""
    return _MD_SPECIAL.sub(r"\\\1", str(text or ""))


# ---------------- email codes ----------------
def _hash_code(email, code):
    return hashlib.sha256(f"{email}:{code}".encode()).hexdigest()


def create_code(email, purpose):
    """Make a new 6-digit code. Returns (ok, code_or_message). Codes are stored hashed."""
    email = normalize_email(email)
    now = int(time.time())
    conn = get_connection()
    try:
        last = conn.execute("SELECT created_at FROM email_codes WHERE email = ? AND purpose = ? "
                            "ORDER BY id DESC LIMIT 1", (email, purpose)).fetchone()
        if last and now - last["created_at"] < RESEND_COOLDOWN_SECONDS:
            wait = RESEND_COOLDOWN_SECONDS - (now - last["created_at"])
            return False, f"Please wait {wait} seconds before asking for a new code."
        recent = conn.execute("SELECT COUNT(*) FROM email_codes WHERE email = ? AND created_at > ?",
                              (email, now - 3600)).fetchone()[0]
        if recent >= MAX_CODES_PER_HOUR:
            return False, "Too many codes requested. Please try again in an hour."
        code = f"{secrets.randbelow(1_000_000):06d}"
        conn.execute("UPDATE email_codes SET used = 1 WHERE email = ? AND purpose = ? AND used = 0", (email, purpose))
        conn.execute("INSERT INTO email_codes (email, purpose, code_hash, expires_at, created_at) VALUES (?,?,?,?,?)",
                     (email, purpose, _hash_code(email, code), now + CODE_TTL_MINUTES * 60, now))
        return True, code
    finally:
        conn.close()


def check_code(email, purpose, code):
    """Returns (ok, message). Each code works once, expires, and allows limited guesses."""
    email = normalize_email(email)
    code = re.sub(r"\D", "", code or "")
    now = int(time.time())
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM email_codes WHERE email = ? AND purpose = ? AND used = 0 "
                           "ORDER BY id DESC LIMIT 1", (email, purpose)).fetchone()
        if not row:
            return False, "No active code. Please request a new one."
        if now > row["expires_at"]:
            conn.execute("UPDATE email_codes SET used = 1 WHERE id = ?", (row["id"],))
            return False, "This code has expired. Please request a new one."
        if row["attempts"] >= CODE_MAX_ATTEMPTS:
            conn.execute("UPDATE email_codes SET used = 1 WHERE id = ?", (row["id"],))
            return False, "Too many wrong tries. Please request a new code."
        if len(code) != 6 or not hmac.compare_digest(row["code_hash"], _hash_code(email, code)):
            conn.execute("UPDATE email_codes SET attempts = attempts + 1 WHERE id = ?", (row["id"],))
            left = CODE_MAX_ATTEMPTS - row["attempts"] - 1
            return False, f"Wrong code. {left} tries left."
        conn.execute("UPDATE email_codes SET used = 1 WHERE id = ?", (row["id"],))
        return True, "Code accepted."
    finally:
        conn.close()


def seconds_until_resend(email, purpose):
    conn = get_connection()
    last = conn.execute("SELECT created_at FROM email_codes WHERE email = ? AND purpose = ? ORDER BY id DESC LIMIT 1",
                        (normalize_email(email), purpose)).fetchone()
    conn.close()
    if not last:
        return 0
    return max(0, RESEND_COOLDOWN_SECONDS - (int(time.time()) - last["created_at"]))


# ---------------- security log ----------------
def log_event(event, user_id=None, email=None):
    conn = get_connection()
    conn.execute("INSERT INTO security_events (user_id, email, event, created_at) VALUES (?,?,?,?)",
                 (user_id, normalize_email(email) if email else None, event, int(time.time())))
    conn.close()


def recent_events(user_id, limit=10):
    conn = get_connection()
    rows = conn.execute("SELECT event, created_at FROM security_events WHERE user_id = ? ORDER BY id DESC LIMIT ?",
                        (user_id, limit)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ---------------- signed session token ----------------
def make_token(secret, uid, minutes=SESSION_IDLE_MINUTES):
    exp = int(time.time()) + minutes * 60
    sig = hmac.new(secret.encode(), f"{uid}.{exp}".encode(), hashlib.sha256).hexdigest()[:32]
    return f"{uid}.{exp}.{sig}"


def read_token(secret, token):
    """Return user id if the token is genuine and not expired, else None."""
    try:
        uid, exp, sig = token.split(".")
        good = hmac.new(secret.encode(), f"{uid}.{exp}".encode(), hashlib.sha256).hexdigest()[:32]
        if hmac.compare_digest(sig, good) and int(exp) > time.time():
            return int(uid)
    except (ValueError, AttributeError):
        pass
    return None


def safe_dict(d, keys=("title", "description", "owner_name", "owner_location", "needed_by", "message",
                       "takeaway", "requester_name", "provider_name", "name", "location", "teacher",
                       "learner", "reviewer", "comment", "skill_name", "mode")):
    """Copy of a row with all user-written text escaped for markdown."""
    return {k: (safe(v) if k in keys and isinstance(v, str) else v) for k, v in d.items()}


# ---------------- human check ----------------
def new_challenge():
    a, b = secrets.randbelow(9) + 1, secrets.randbelow(9) + 1
    return f"What is {a} + {b}?", str(a + b)


MAX_SIGNUPS_PER_HOUR = 30  # across the whole app: stops bots mass-creating accounts


def signup_flood():
    conn = get_connection()
    n = conn.execute("SELECT COUNT(*) FROM security_events WHERE event = 'account_created' AND created_at > ?",
                     (int(time.time()) - 3600,)).fetchone()[0]
    conn.close()
    return n >= MAX_SIGNUPS_PER_HOUR
