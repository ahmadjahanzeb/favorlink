"""Create, show and close favors and learning sessions."""
from database import CATEGORIES, SESSION_CREDITS, get_connection
from security import clean

LISTING_SELECT = """
    SELECT l.*, u.name AS owner_name, u.location AS owner_location,
           (SELECT ROUND(AVG(rating), 1) FROM reviews WHERE reviewed_user_id = u.id) AS owner_rating,
           (SELECT COUNT(*) FROM exchanges WHERE provider_id = u.id AND status = 'completed') AS owner_helped
    FROM listings l JOIN users u ON u.id = l.user_id
"""


def create_listing(user_id, kind, title, description, category, listing_type,
                   credit_cost=None, duration_min=None, mode=None, needed_by="", urgent=False):
    title, description = clean(title, "title"), clean(description, "description")
    needed_by = clean(needed_by, "city")
    if len(title) < 4:
        return False, "Title must be at least 4 characters."
    if kind not in ("favor", "session"):
        return False, "Choose favor or learning session."
    if category not in CATEGORIES:
        return False, "Please choose a category."
    if listing_type not in ("offer", "request"):
        return False, "Invalid listing type."
    if kind == "session":
        if duration_min not in SESSION_CREDITS:
            return False, "Choose a session length."
        credit_cost = SESSION_CREDITS[duration_min]  # price is set by length, not by the user
    elif not isinstance(credit_cost, int) or not 1 <= credit_cost <= 5:
        return False, "Credits must be a whole number from 1 to 5."
    conn = get_connection()
    conn.execute(
        "INSERT INTO listings (user_id, kind, title, description, category, listing_type, credit_cost, "
        "duration_min, mode, needed_by, urgent) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (user_id, kind, title, description, category, listing_type, credit_cost,
         duration_min if kind == "session" else None, (mode if mode in ("Online", "In person") else "Online") if kind == "session" else None,
         needed_by, int(bool(urgent))),
    )
    conn.close()
    return True, "Published! Others can see it now."


def get_user_listings(user_id):
    conn = get_connection()
    rows = conn.execute(LISTING_SELECT + " WHERE l.user_id = ? ORDER BY l.created_at DESC", (user_id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def set_listing_status(listing_id, user_id, status):
    """Only the owner can change a listing (the WHERE clause enforces it)."""
    if status not in ("active", "closed"):
        return False
    conn = get_connection()
    cur = conn.execute("UPDATE listings SET status = ? WHERE id = ? AND user_id = ?", (status, listing_id, user_id))
    conn.close()
    return cur.rowcount == 1


def get_active_listings(listing_type, exclude_user_id=None, kind=None):
    conn = get_connection()
    sql = LISTING_SELECT + " WHERE l.status = 'active' AND l.listing_type = ?"
    params = [listing_type]
    if exclude_user_id is not None:
        sql += " AND l.user_id != ?"
        params.append(exclude_user_id)
    if kind:
        sql += " AND l.kind = ?"
        params.append(kind)
    rows = conn.execute(sql + " ORDER BY l.urgent DESC, l.created_at DESC", params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_owner_skills(user_ids):
    if not user_ids:
        return {}
    conn = get_connection()
    marks = ",".join("?" * len(user_ids))
    rows = conn.execute(
        f"SELECT user_id, skill_name FROM skills WHERE skill_type = 'offered' AND user_id IN ({marks})",
        list(user_ids),
    ).fetchall()
    conn.close()
    out = {}
    for r in rows:
        out.setdefault(r["user_id"], []).append(r["skill_name"])
    return out
