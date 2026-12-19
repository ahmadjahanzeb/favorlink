"""Registration, email verification, secure login, password reset and profile/skill management."""
import sqlite3
import time

from werkzeug.security import check_password_hash, generate_password_hash

import mailer
from database import DEMO_PASSWORD, STARTER_CREDITS, get_connection
from security import (LOCK_MINUTES, MAX_FAILED_LOGINS, check_code, clean, create_code, log_event,
                      signup_flood,
                      normalize_email, validate_city, validate_email, validate_name, validate_password)

DEMO_EMAILS = {f"{n}@demo.com" for n in ("ahmed", "ali", "hamza", "sana", "fatima", "zainab", "usman", "hira",
                                           "bilal", "maryam", "saad")}
_DUMMY_HASH = generate_password_hash("timing-equaliser-not-a-real-password")


def register_user(name, email, password, location="", confirm=None):
    """Create an UNVERIFIED account. Returns (ok, message)."""
    ok, name = validate_name(name)
    if not ok:
        return False, name
    ok, email = validate_email(email)
    if not ok:
        return False, email
    ok, location = validate_city(location)
    if not ok:
        return False, location
    ok, msg = validate_password(password, name, email)
    if not ok:
        return False, msg
    if confirm is not None and confirm != password:
        return False, "The two passwords don't match."
    if signup_flood():
        return False, "Too many new accounts right now. Please try again in an hour."

    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        cur = conn.execute(
            "INSERT INTO users (name, email, password_hash, location, credits, email_verified) VALUES (?,?,?,?,?,0)",
            (name, email, generate_password_hash(password), location, STARTER_CREDITS),
        )
        conn.execute("INSERT INTO transactions (user_id, amount, transaction_type) VALUES (?,?, 'starter_bonus')",
                     (cur.lastrowid, STARTER_CREDITS))
        conn.execute("COMMIT")
        log_event("account_created", cur.lastrowid, email)
        return True, "Account created! Now verify your email."
    except sqlite3.IntegrityError:
        conn.execute("ROLLBACK")
        return False, "An account with this email already exists. Try logging in."
    finally:
        conn.close()


def _user_by_email(email):
    conn = get_connection()
    row = conn.execute("SELECT * FROM users WHERE email = ?", (normalize_email(email),)).fetchone()
    conn.close()
    return dict(row) if row else None


def login_user(email, password):
    """Returns (status, user, message). status: ok | unverified | locked | bad."""
    email = normalize_email(email)
    password = (password or "")[:128]
    user = _user_by_email(email)
    now = int(time.time())
    if not user:
        check_password_hash(_DUMMY_HASH, password)  # same time as a real check: hides which emails exist
        log_event("login_failed_unknown_email", None, email)
        return "bad", None, "Wrong email or password."
    if user["locked_until"] > now:
        mins = (user["locked_until"] - now) // 60 + 1
        log_event("login_blocked_locked", user["id"], email)
        return "locked", None, f"Too many failed attempts. Account locked, try again in {mins} minute(s)."
    conn = get_connection()
    try:
        if not check_password_hash(user["password_hash"], password):
            fails = user["failed_logins"] + 1
            if fails >= MAX_FAILED_LOGINS:
                conn.execute("UPDATE users SET failed_logins = 0, locked_until = ? WHERE id = ?",
                             (now + LOCK_MINUTES * 60, user["id"]))
                log_event("account_locked", user["id"], email)
                mailer.send_alert(email, "FavorLink: your account was locked",
                                  f"Someone entered a wrong password {MAX_FAILED_LOGINS} times, so we locked your "
                                  f"account for {LOCK_MINUTES} minutes. If it was you, just wait and try again.")
                return "locked", None, f"Too many failed attempts. Account locked for {LOCK_MINUTES} minutes."
            conn.execute("UPDATE users SET failed_logins = ? WHERE id = ?", (fails, user["id"]))
            log_event("login_failed", user["id"], email)
            left = MAX_FAILED_LOGINS - fails
            return "bad", None, f"Wrong email or password. {left} attempt(s) left before a {LOCK_MINUTES}-minute lock."
        conn.execute("UPDATE users SET failed_logins = 0, locked_until = 0 WHERE id = ?", (user["id"],))
        if not user["email_verified"]:
            return "unverified", user, "Please verify your email first."
        conn.execute("UPDATE users SET last_login_at = ? WHERE id = ?", (now, user["id"]))
        log_event("login_success", user["id"], email)
        return "ok", user, "Welcome back!"
    finally:
        conn.close()


def demo_login(email):
    """One-click login for the public demo accounts only."""
    email = normalize_email(email)
    if email not in DEMO_EMAILS:
        return None
    status, user, _ = login_user(email, DEMO_PASSWORD)
    return user if status == "ok" else None


def send_code(email, purpose):
    """Create and email a code. Returns (ok, message, code_to_show_in_demo_mode_or_None)."""
    email = normalize_email(email)
    user = _user_by_email(email)
    generic = "If an account exists for this email, we've sent a 6-digit code. Check your inbox and spam folder."
    if not user or (purpose == "verify" and user["email_verified"]):
        return True, generic, None  # same answer either way, so nobody can test which emails are registered
    ok, code = create_code(email, purpose)
    if not ok:
        return False, code, None
    log_event(f"code_sent_{purpose}", user["id"], email)
    if mailer.send_code(email, code, purpose):
        return True, f"We've sent a 6-digit code to {email}. Check your inbox and spam folder.", None
    if mailer.email_enabled():
        return False, "We couldn't send the email right now. Please try again in a minute.", None
    return True, "Demo mode: email sending isn't set up, so your code is shown below.", code


def verify_email(email, code):
    email = normalize_email(email)
    ok, msg = check_code(email, "verify", code)
    if not ok:
        return False, msg, None
    conn = get_connection()
    conn.execute("UPDATE users SET email_verified = 1, last_login_at = ? WHERE email = ?", (int(time.time()), email))
    conn.close()
    user = _user_by_email(email)
    log_event("email_verified", user["id"], email)
    return True, "Email verified! Welcome to FavorLink 🎉", user


def reset_password(email, code, new_password, confirm):
    email = normalize_email(email)
    user = _user_by_email(email)
    if not user:
        return False, "Wrong or expired code."
    ok, msg = validate_password(new_password, user["name"], email)
    if not ok:
        return False, msg
    if new_password != confirm:
        return False, "The two passwords don't match."
    ok, msg = check_code(email, "reset", code)
    if not ok:
        return False, msg
    conn = get_connection()
    # a reset also proves the person owns the inbox, so mark verified and unlock
    conn.execute("UPDATE users SET password_hash = ?, email_verified = 1, failed_logins = 0, locked_until = 0 "
                 "WHERE id = ?", (generate_password_hash(new_password), user["id"]))
    conn.close()
    log_event("password_reset", user["id"], email)
    mailer.send_alert(email, "Your FavorLink password was reset",
                      "Your password was just reset using a code sent to this email.")
    return True, "Password changed. You can log in now."


def change_password(user_id, current, new_password, confirm):
    conn = get_connection()
    row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    if not row or not check_password_hash(row["password_hash"], current or ""):
        log_event("password_change_failed", user_id, row["email"] if row else None)
        return False, "Your current password is wrong."
    if row["email"] in DEMO_EMAILS:
        return False, "Demo accounts can't change their password (other judges use them too)."
    ok, msg = validate_password(new_password, row["name"], row["email"])
    if not ok:
        return False, msg
    if new_password != confirm:
        return False, "The two new passwords don't match."
    if check_password_hash(row["password_hash"], new_password):
        return False, "The new password must be different from the current one."
    conn = get_connection()
    conn.execute("UPDATE users SET password_hash = ? WHERE id = ?", (generate_password_hash(new_password), user_id))
    conn.close()
    log_event("password_changed", user_id, row["email"])
    mailer.send_alert(row["email"], "Your FavorLink password was changed",
                      "Your password was just changed from inside your account.")
    return True, "Password changed."


def get_user(user_id):
    conn = get_connection()
    user = conn.execute(
        "SELECT id, name, email, location, bio, credits, created_at, email_verified, last_login_at FROM users WHERE id = ?", (user_id,)
    ).fetchone()
    conn.close()
    return dict(user) if user else None


def update_profile(user_id, name, location, bio):
    ok, name = validate_name(name)
    if not ok:
        return False, name
    ok, location = validate_city(location)
    if not ok:
        return False, location
    conn = get_connection()
    conn.execute("UPDATE users SET name = ?, location = ?, bio = ? WHERE id = ?",
                 (name, location, clean(bio, "bio"), user_id))
    conn.close()
    return True, "Profile updated."


def get_skills(user_id):
    conn = get_connection()
    rows = conn.execute("SELECT * FROM skills WHERE user_id = ? ORDER BY skill_type, skill_name",
                        (user_id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def add_skill(user_id, skill_name, skill_type, proficiency=None):
    skill_name = clean(skill_name, "skill")
    if len(skill_name) < 2:
        return False, "Skill name must be at least 2 characters."
    if skill_type not in ("offered", "wanted"):
        return False, "Invalid skill type."
    conn = get_connection()
    try:
        conn.execute("INSERT INTO skills (user_id, skill_name, skill_type, proficiency) VALUES (?,?,?,?)",
                     (user_id, skill_name, skill_type, proficiency))
        return True, f"Added '{skill_name}'."
    except sqlite3.IntegrityError:
        return False, "You already listed this skill."
    finally:
        conn.close()


def delete_skill(user_id, skill_id):
    conn = get_connection()
    conn.execute("DELETE FROM skills WHERE id = ? AND user_id = ?", (skill_id, user_id))
    conn.close()


def get_rating(user_id):
    conn = get_connection()
    row = conn.execute("SELECT AVG(rating) AS avg, COUNT(*) AS n FROM reviews WHERE reviewed_user_id = ?",
                       (user_id,)).fetchone()
    conn.close()
    return (round(row["avg"], 1) if row["avg"] else None), row["n"]


def get_reviews_for(user_id):
    conn = get_connection()
    rows = conn.execute("""
        SELECT r.rating, r.comment, r.created_at, u.name AS reviewer
        FROM reviews r JOIN users u ON u.id = r.reviewer_id
        WHERE r.reviewed_user_id = ? ORDER BY r.created_at DESC
    """, (user_id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ---------- FavorLoop reputation ----------
LEVELS = [(6, "🏆 Community Hero"), (3, "⭐ Trusted Neighbour"), (1, "🤝 Helper"), (0, "🌱 Newcomer")]


def level_for(favors_done):
    for need, name in LEVELS:
        if favors_done >= need:
            return name


def get_reputation(user_id):
    conn = get_connection()
    done = conn.execute("SELECT COUNT(*) FROM exchanges WHERE provider_id = ? AND status = 'completed'",
                        (user_id,)).fetchone()[0]
    received = conn.execute("SELECT COUNT(*) FROM exchanges WHERE requester_id = ? AND status = 'completed'",
                            (user_id,)).fetchone()[0]
    conn.close()
    avg, n = get_rating(user_id)
    nxt = next((need for need, _ in reversed(LEVELS) if need > done), None)
    return {"favors_done": done, "favors_received": received, "rating": avg, "reviews": n,
            "level": level_for(done), "next_level_at": nxt}


def leaderboard(city=None, limit=10):
    conn = get_connection()
    sql = """
        SELECT u.id, u.name, u.location,
               COUNT(e.id) AS favors_done,
               COALESCE(SUM(e.agreed_credits), 0) AS credits_earned,
               (SELECT ROUND(AVG(rating), 1) FROM reviews WHERE reviewed_user_id = u.id) AS rating
        FROM users u JOIN exchanges e ON e.provider_id = u.id AND e.status = 'completed'
    """
    params = []
    if city:
        sql += " WHERE LOWER(u.location) = LOWER(?)"
        params.append(city.strip())
    sql += " GROUP BY u.id ORDER BY favors_done DESC, credits_earned DESC, rating DESC LIMIT ?"
    rows = conn.execute(sql, params + [limit]).fetchall()
    conn.close()
    return [dict(r, level=level_for(r["favors_done"])) for r in rows]


def community_stats():
    conn = get_connection()
    row = conn.execute("""
        SELECT (SELECT COUNT(*) FROM users) AS members,
               (SELECT COUNT(*) FROM exchanges WHERE status='completed') AS favors,
               (SELECT COALESCE(SUM(agreed_credits),0) FROM exchanges WHERE status='completed') AS credits
    """).fetchone()
    conn.close()
    return dict(row)
