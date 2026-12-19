"""Real community data for the design: constellation map, live activity feed, give/receive ring, greeting."""
import html
import math
from datetime import datetime, timedelta, timezone

from database import get_connection

PKT = timezone(timedelta(hours=5))


def greeting(name, city=""):
    h = datetime.now(PKT).hour
    if 5 <= h < 12:
        hello = "Subha bakhair"
    elif 12 <= h < 17:
        hello = "Assalam-o-alaikum"
    elif 17 <= h < 21:
        hello = "Shaam bakhair"
    else:
        hello = "Shab bakhair"
    return f"{hello}, {name}" + (f" · {city}" if city else "")


def links_this_week(city=None):
    conn = get_connection()
    sql = """SELECT COUNT(*) FROM exchanges e JOIN users u ON u.id = e.provider_id
             WHERE e.status = 'completed' AND e.updated_at >= datetime('now', '-7 days')"""
    params = []
    if city:
        sql += " AND LOWER(u.location) = LOWER(?)"
        params.append(city)
    n = conn.execute(sql, params).fetchone()[0]
    conn.close()
    return n


def give_receive(user_id):
    conn = get_connection()
    gave = conn.execute("SELECT COUNT(*) FROM exchanges WHERE provider_id = ? AND status='completed'", (user_id,)).fetchone()[0]
    got = conn.execute("SELECT COUNT(*) FROM exchanges WHERE requester_id = ? AND status='completed'", (user_id,)).fetchone()[0]
    conn.close()
    return gave, got


def activity_feed(limit=6):
    conn = get_connection()
    rows = conn.execute("""
        SELECT p.name AS helper, r.name AS helped, l.title, l.kind, e.agreed_credits
        FROM exchanges e JOIN users p ON p.id = e.provider_id JOIN users r ON r.id = e.requester_id
        JOIN listings l ON l.id = e.listing_id
        WHERE e.status = 'completed' ORDER BY e.updated_at DESC, e.id DESC LIMIT ?""", (limit,)).fetchall()
    conn.close()
    out = []
    for r in rows:
        verb = "taught" if r["kind"] == "session" else "helped"
        out.append(f"<b>{html.escape(r['helper'])}</b> {verb} {html.escape(r['helped'])} · "
                   f"{html.escape(r['title'][:40])} · <span class='fl-plus'>+{r['agreed_credits']}</span>")
    return out


# ---------------- constellation ----------------
def _graph(limit_nodes=40):
    conn = get_connection()
    users = conn.execute("SELECT id, name FROM users ORDER BY id LIMIT ?", (limit_nodes,)).fetchall()
    edges = conn.execute("""SELECT requester_id, provider_id, MAX(id) AS last FROM exchanges
                            WHERE status = 'completed' GROUP BY requester_id, provider_id ORDER BY last""").fetchall()
    helped = dict(conn.execute("SELECT provider_id, COUNT(*) FROM exchanges WHERE status='completed' "
                               "GROUP BY provider_id").fetchall())
    conn.close()
    return users, edges, helped


def constellation_svg(me=None, width=320, height=210):
    """SVG of the community: members are stars, completed exchanges are links.
    The newest link animates; the current user glows in sunshine yellow."""
    users, edges, helped = _graph()
    if not users:
        return ""
    n = len(users)
    pos = {}
    cx, cy = width / 2, height / 2
    golden = math.pi * (3 - math.sqrt(5))
    for i, u in enumerate(users):  # sunflower spiral layout: even, organic spread
        r = math.sqrt((i + 0.5) / n)
        a = i * golden
        pos[u["id"]] = (cx + r * (width / 2 - 30) * math.cos(a), cy + r * (height / 2 - 30) * math.sin(a))
    parts = [f'<svg viewBox="0 0 {width} {height}" width="100%" style="max-height:240px;display:block" role="img" aria-label="Community map">'
             '<title>Community map: members are stars, every completed favor or lesson is a link</title>']
    # faint background stars
    for i in range(26):
        x, y = (i * 73) % width, (i * 41 + 13) % height
        parts.append(f'<circle cx="{x}" cy="{y}" r="0.9" fill="#3F7A66" opacity=".6"/>')
    valid = [e for e in edges if e["requester_id"] in pos and e["provider_id"] in pos]
    for k, e in enumerate(valid):
        (x1, y1), (x2, y2) = pos[e["requester_id"]], pos[e["provider_id"]]
        newest = k == len(valid) - 1
        if newest:
            parts.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#FFC93C" '
                         'stroke-width="2.4" stroke-dasharray="6 4" stroke-linecap="round">'
                         '<animate attributeName="stroke-dashoffset" from="40" to="0" dur="1.6s" repeatCount="indefinite"/></line>')
        else:
            parts.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#3E8C72" '
                         'stroke-width="1.3" opacity=".85"/>')
    for u in users:
        x, y = pos[u["id"]]
        size = 4 + min(6, helped.get(u["id"], 0) * 1.5)
        if u["id"] == me:
            parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{size + 4:.1f}" fill="#FFC93C" stroke="#fff" stroke-width="2">'
                         f'<animate attributeName="r" values="{size + 4:.1f};{size + 6:.1f};{size + 4:.1f}" dur="2s" repeatCount="indefinite"/></circle>'
                         f'<text x="{x:.1f}" y="{y + size + 17:.1f}" text-anchor="middle" font-size="11" fill="#fff" '
                         'font-family="Nunito, sans-serif" font-weight="700">You</text>')
        else:
            color = "#12B886" if helped.get(u["id"]) else "#7FD8B8"
            parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{size:.1f}" fill="{color}">'
                         f'<title>{html.escape(u["name"])}</title></circle>')
    parts.append("</svg>")
    return "".join(parts)


def ring_svg(gave, got, size=96):
    total = gave + got
    r, c = 34, 2 * math.pi * 34
    share = gave / total if total else 0
    dash = f"{c * share:.1f} {c:.1f}"
    return (f'<svg viewBox="0 0 90 90" width="{size}" height="{size}" role="img" aria-label="Helped {gave}, received {got}">'
            f'<circle cx="45" cy="45" r="{r}" fill="none" stroke="{"#FFC93C" if total else "#E3ECE7"}" stroke-width="11"/>'
            f'<circle cx="45" cy="45" r="{r}" fill="none" stroke="#12B886" stroke-width="11" stroke-linecap="round" '
            f'stroke-dasharray="{dash}" transform="rotate(-90 45 45)" class="fl-ring"/>'
            f'<text x="45" y="51" text-anchor="middle" font-size="18" font-weight="800" fill="#1B2A24" '
            f'font-family="Nunito, sans-serif">{total}</text></svg>')


def ring_caption(gave, got):
    if gave + got == 0:
        return "Your first exchange starts the ring"
    if gave > got * 2:
        return "Super giver! Treat yourself to some help"
    if got > gave * 2:
        return "Time to give back a favor or two"
    return "Nicely balanced"
