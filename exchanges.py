"""Exchange lifecycle and the credit ledger.

Flow:  pending --accept--> accepted --both confirm--> completed
          |                   |
          +--reject/cancel    +--cancel (refund to requester)

Credits are reserved (taken from the requester) when the provider accepts,
and paid to the provider only after BOTH people confirm completion.
Every credit movement writes a row in `transactions` inside one DB transaction.
"""
import secrets

from database import get_connection
from security import clean

MIN_TAKEAWAY = 15


class ExchangeError(Exception):
    pass


def _run(fn):
    """Run fn(conn) inside BEGIN IMMEDIATE ... COMMIT, rolling back on any error."""
    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        result = fn(conn)
        conn.execute("COMMIT")
        return result
    except Exception:
        conn.execute("ROLLBACK")
        raise
    finally:
        conn.close()


def _ledger(conn, exchange_id, user_id, amount, ttype):
    conn.execute("UPDATE users SET credits = credits + ? WHERE id = ?", (amount, user_id))
    conn.execute(
        "INSERT INTO transactions (exchange_id, user_id, amount, transaction_type) VALUES (?,?,?,?)",
        (exchange_id, user_id, amount, ttype),
    )


def request_exchange(listing_id, user_id, message=""):
    """User responds to a listing.
    - On an OFFER: user is the requester (pays), listing owner is the provider.
    - On a REQUEST: user is the provider (helps), listing owner is the requester (pays)."""
    def work(conn):
        listing = conn.execute("SELECT * FROM listings WHERE id = ? AND status = 'active'", (listing_id,)).fetchone()
        if not listing:
            raise ExchangeError("This listing is no longer available.")
        if listing["user_id"] == user_id:
            raise ExchangeError("You cannot start an exchange with yourself.")

        if listing["listing_type"] == "offer":
            requester_id, provider_id = user_id, listing["user_id"]
        else:
            requester_id, provider_id = listing["user_id"], user_id

        dup = conn.execute("""
            SELECT 1 FROM exchanges WHERE listing_id = ? AND requester_id = ? AND provider_id = ?
            AND status IN ('pending', 'accepted')
        """, (listing_id, requester_id, provider_id)).fetchone()
        if dup:
            raise ExchangeError("You already have an open exchange for this listing.")

        open_n = conn.execute("SELECT COUNT(*) FROM exchanges WHERE (requester_id = ? OR provider_id = ?) "
                              "AND status = 'pending'", (user_id, user_id)).fetchone()[0]
        if open_n >= 10:
            raise ExchangeError("You have 10 pending requests. Wait for answers before sending more.")

        if listing["listing_type"] == "offer":
            credits = conn.execute("SELECT credits FROM users WHERE id = ?", (requester_id,)).fetchone()["credits"]
            if credits < listing["credit_cost"]:
                raise ExchangeError(f"You need {listing['credit_cost']} credits but have {credits}. "
                                    "Earn credits by helping others first!")

        cur = conn.execute("""
            INSERT INTO exchanges (listing_id, requester_id, provider_id, agreed_credits, message)
            VALUES (?,?,?,?,?)
        """, (listing_id, requester_id, provider_id, listing["credit_cost"], clean(message, "message")))
        return cur.lastrowid
    return _run(work)


def _get_open(conn, exchange_id, status):
    ex = conn.execute("SELECT * FROM exchanges WHERE id = ? AND status = ?", (exchange_id, status)).fetchone()
    if not ex:
        raise ExchangeError("Exchange not found or already processed.")
    return ex


def respond_to_exchange(exchange_id, user_id, accept):
    """The person who received the request accepts or rejects it.
    For offers that's the provider; for requests that's the requester (listing owner)."""
    def work(conn):
        ex = _get_open(conn, exchange_id, "pending")
        listing = conn.execute("SELECT listing_type, user_id FROM listings WHERE id = ?", (ex["listing_id"],)).fetchone()
        if listing["user_id"] != user_id:
            raise ExchangeError("Only the listing owner can respond to this request.")
        if not accept:
            conn.execute("UPDATE exchanges SET status='rejected', updated_at=CURRENT_TIMESTAMP WHERE id = ?", (exchange_id,))
            return "rejected"
        cost = ex["agreed_credits"]
        credits = conn.execute("SELECT credits FROM users WHERE id = ?", (ex["requester_id"],)).fetchone()["credits"]
        if credits < cost:
            raise ExchangeError(f"The requester has only {credits} credits; {cost} needed.")
        _ledger(conn, exchange_id, ex["requester_id"], -cost, "reserve")
        kind = conn.execute("SELECT kind FROM listings WHERE id = ?", (ex["listing_id"],)).fetchone()["kind"]
        code = f"{secrets.randbelow(10000):04d}" if kind == "session" else None
        conn.execute("UPDATE exchanges SET status='accepted', session_code=?, updated_at=CURRENT_TIMESTAMP WHERE id = ?",
                     (code, exchange_id))
        return "accepted"
    return _run(work)


def cancel_exchange(exchange_id, user_id):
    """Either party can cancel. If credits were reserved, they go back to the requester."""
    def work(conn):
        ex = conn.execute("SELECT * FROM exchanges WHERE id = ? AND status IN ('pending','accepted')",
                          (exchange_id,)).fetchone()
        if not ex:
            raise ExchangeError("Exchange not found or already closed.")
        if user_id not in (ex["requester_id"], ex["provider_id"]):
            raise ExchangeError("Not your exchange.")
        if ex["status"] == "accepted":
            _ledger(conn, exchange_id, ex["requester_id"], ex["agreed_credits"], "refund")
        conn.execute("UPDATE exchanges SET status='cancelled', updated_at=CURRENT_TIMESTAMP WHERE id = ?", (exchange_id,))
        return ex["status"] == "accepted"
    return _run(work)


def confirm_completion(exchange_id, user_id, code=None, takeaway=None):
    """Each side confirms. When both have confirmed, the provider is paid (exactly once).
    Learning sessions are VERIFIED: the learner must enter the teacher's session code
    and write what they learned."""
    def work(conn):
        ex = _get_open(conn, exchange_id, "accepted")
        if user_id == ex["requester_id"]:
            if ex["session_code"]:
                if (code or "").strip() != ex["session_code"]:
                    raise ExchangeError("Wrong session code. Ask your teacher for the 4-digit code shown on their screen.")
                tk = clean(takeaway, "takeaway")
                if len(tk) < MIN_TAKEAWAY:
                    raise ExchangeError(f"Write at least {MIN_TAKEAWAY} characters about what you learned.")
                conn.execute("UPDATE exchanges SET takeaway=? WHERE id = ?", (tk, exchange_id))
            conn.execute("UPDATE exchanges SET requester_confirmed=1, updated_at=CURRENT_TIMESTAMP WHERE id = ?", (exchange_id,))
        elif user_id == ex["provider_id"]:
            conn.execute("UPDATE exchanges SET provider_confirmed=1, updated_at=CURRENT_TIMESTAMP WHERE id = ?", (exchange_id,))
        else:
            raise ExchangeError("Not your exchange.")
        ex = conn.execute("SELECT * FROM exchanges WHERE id = ?", (exchange_id,)).fetchone()
        if ex["requester_confirmed"] and ex["provider_confirmed"]:
            # status guard in WHERE makes double payment impossible
            cur = conn.execute("UPDATE exchanges SET status='completed', updated_at=CURRENT_TIMESTAMP "
                               "WHERE id = ? AND status='accepted'", (exchange_id,))
            if cur.rowcount == 1:
                _ledger(conn, exchange_id, ex["provider_id"], ex["agreed_credits"], "earn")
            return "completed"
        return "waiting"
    return _run(work)


def add_review(exchange_id, reviewer_id, rating, comment=""):
    def work(conn):
        ex = conn.execute("SELECT * FROM exchanges WHERE id = ? AND status='completed'", (exchange_id,)).fetchone()
        if not ex:
            raise ExchangeError("You can only review completed exchanges.")
        if reviewer_id not in (ex["requester_id"], ex["provider_id"]):
            raise ExchangeError("Not your exchange.")
        if not 1 <= int(rating) <= 5:
            raise ExchangeError("Rating must be 1 to 5.")
        other = ex["provider_id"] if reviewer_id == ex["requester_id"] else ex["requester_id"]
        if conn.execute("SELECT 1 FROM reviews WHERE exchange_id = ? AND reviewer_id = ?",
                        (exchange_id, reviewer_id)).fetchone():
            raise ExchangeError("You already reviewed this exchange.")
        conn.execute("INSERT INTO reviews (exchange_id, reviewer_id, reviewed_user_id, rating, comment) VALUES (?,?,?,?,?)",
                     (exchange_id, reviewer_id, other, int(rating), clean(comment, "comment")))
    return _run(work)


def get_user_exchanges(user_id):
    conn = get_connection()
    rows = conn.execute("""
        SELECT e.*, l.title, l.listing_type, l.kind, l.duration_min, l.user_id AS listing_owner_id,
               r.name AS requester_name, p.name AS provider_name,
               (SELECT 1 FROM reviews WHERE exchange_id = e.id AND reviewer_id = ?) AS i_reviewed
        FROM exchanges e
        JOIN listings l ON l.id = e.listing_id
        JOIN users r ON r.id = e.requester_id
        JOIN users p ON p.id = e.provider_id
        WHERE e.requester_id = ? OR e.provider_id = ?
        ORDER BY e.updated_at DESC, e.id DESC
    """, (user_id, user_id, user_id)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_transactions(user_id):
    conn = get_connection()
    rows = conn.execute("""
        SELECT t.created_at, t.transaction_type, t.amount, l.title
        FROM transactions t
        LEFT JOIN exchanges e ON e.id = t.exchange_id
        LEFT JOIN listings l ON l.id = e.listing_id
        WHERE t.user_id = ? ORDER BY t.id DESC
    """, (user_id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def wallet_summary(user_id):
    """Balance, reserved (in accepted exchanges as requester) and ledger check."""
    conn = get_connection()
    balance = conn.execute("SELECT credits FROM users WHERE id = ?", (user_id,)).fetchone()["credits"]
    ledger = conn.execute("SELECT COALESCE(SUM(amount),0) FROM transactions WHERE user_id = ?", (user_id,)).fetchone()[0]
    reserved = conn.execute("SELECT COALESCE(SUM(agreed_credits),0) FROM exchanges "
                            "WHERE requester_id = ? AND status='accepted'", (user_id,)).fetchone()[0]
    earned = conn.execute("SELECT COALESCE(SUM(amount),0) FROM transactions WHERE user_id = ? "
                          "AND transaction_type='earn'", (user_id,)).fetchone()[0]
    conn.close()
    return {"balance": balance, "reserved": reserved, "earned": earned, "ledger_ok": balance == ledger}


def learning_passport(user_id):
    """Verified sessions this user LEARNED and TAUGHT."""
    conn = get_connection()
    q = """
        SELECT e.id, e.updated_at AS date, l.title, l.category, l.duration_min, e.takeaway,
               r.name AS learner, p.name AS teacher,
               (SELECT rating FROM reviews WHERE exchange_id = e.id AND reviewer_id = e.requester_id) AS rating
        FROM exchanges e JOIN listings l ON l.id = e.listing_id
        JOIN users r ON r.id = e.requester_id JOIN users p ON p.id = e.provider_id
        WHERE l.kind = 'session' AND e.status = 'completed' AND e.{} = ?
        ORDER BY e.updated_at DESC
    """
    learned = [dict(r) for r in conn.execute(q.format("requester_id"), (user_id,)).fetchall()]
    taught = [dict(r) for r in conn.execute(q.format("provider_id"), (user_id,)).fetchall()]
    conn.close()
    return learned, taught
