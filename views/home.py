import html

import streamlit as st

from auth import get_reputation, get_skills
from community import (activity_feed, constellation_svg, give_receive, greeting, links_this_week, ring_caption,
                       ring_svg)
from exchanges import get_user_exchanges, wallet_summary
from listings import get_user_listings
from matching import smart_matches
from ui import listing_card, require_user

user = require_user()
uid = user["id"]
w = wallet_summary(uid)
rep = get_reputation(uid)
exs = get_user_exchanges(uid)

import style

# ---------- sticker-board hero ----------
city = user["location"] or ""
left, right = st.columns([1.15, 0.85], gap="large", vertical_alignment="center")
with left:
    st.markdown(f"""<div class="sb-eyebrow">{html.escape(greeting(user['name'], city))}</div>
    <div class="sb-h1">Help a little.<br><span class="hl">Learn a lot.</span></div>
    <div class="sb-lead">You have <b>🪙 {w['balance']} credits</b>. Spend them on any favor or lesson, or earn more by helping.</div>""",
                unsafe_allow_html=True)
    st.write("")
    a, b = st.columns(2, gap="medium")
    if a.button("Do a favor →", key="tile_favor", width="stretch"):
        st.session_state["bkind"] = "🤝 Favors"
        st.session_state["bshow"] = "Requests (people who need help)"
        st.session_state["explore_tab"] = "browse"
        st.switch_page("views/explore.py")
    if b.button("Learn something →", key="tile_learn", width="stretch"):
        st.session_state["bkind"] = "🎓 Learning sessions"
        st.session_state["bshow"] = "Offers"
        st.session_state["explore_tab"] = "browse"
        st.switch_page("views/explore.py")
with right:
    SHORT_LV = rep["level"]
    st.markdown(style.hands_art(SHORT_LV, "✅ Verified", f"{w['balance']}"), unsafe_allow_html=True)

with st.container(key="askbar"):
    a, b = st.columns([5, 1], vertical_alignment="center")
    q = a.text_input("Ask for anything", placeholder="✨ Ask for anything: “fix my fan”, “learn Excel”, “sofa shifting”…",
                     label_visibility="collapsed", key="home_ask", max_chars=80)
    if b.button("Find", width="stretch") or q:
        if q.strip():
            st.session_state["smart_q"] = q.strip()
            st.session_state.pop("home_ask", None)
            st.session_state["explore_tab"] = "smart"
            st.switch_page("views/explore.py")

st.markdown(style.live_strip(activity_feed()), unsafe_allow_html=True)
st.write("")
# ---------- my numbers + give/receive ring ----------
gave, got = give_receive(uid)
left, right = st.columns([2.2, 1], gap="medium")
with left:
    c1, c2, c3 = st.columns(3)
    c1.metric("🪙 Credits", w["balance"])
    c2.metric("🔒 Held", w["reserved"])
    SHORT = {"🌱 Newcomer": "🌱 New", "🤝 Helper": "🤝 Helper", "⭐ Trusted Neighbour": "⭐ Trusted",
             "🏆 Community Hero": "🏆 Hero"}
    c3.metric("Trust level", SHORT.get(rep["level"], rep["level"]), help=rep["level"])
    if rep["next_level_at"]:
        st.progress(rep["favors_done"] / rep["next_level_at"],
                    text=f"Help {rep['next_level_at'] - rep['favors_done']} more time(s) to reach the next trust level")
with right:
    st.markdown(f"""<div class="fl-ringbox">{ring_svg(gave, got)}
      <div class="k"><b>Give & receive</b><br><span style="color:#0B6B4A">● Helped {gave}</span><br>
      <span style="color:#7A5600">● Received {got}</span><br><span class="fl-muted">{ring_caption(gave, got)}</span></div></div>""",
                unsafe_allow_html=True)

# ---------- community map ----------
links = links_this_week(city or None) if city else 0
where = "your city"
if not links:
    links, where = links_this_week(), "the community"
with st.expander(f"🌌 Community map: {where} made {links} new link{'s' if links != 1 else ''} this week", expanded=False):
    st.markdown(f"<div style='background:#0F2A22;border:2px solid #1B1B1B;border-radius:20px;padding:.8rem;"
                f"box-shadow:5px 5px 0 #1B1B1B'>{constellation_svg(me=uid)}</div>", unsafe_allow_html=True)
    st.caption("Each dot is a member, each line a completed favor or lesson. You're the yellow star.")

# ---------- what needs me ----------
waiting = [e for e in exs if e["status"] == "pending" and e["listing_owner_id"] == uid]
todo = [e for e in exs if e["status"] == "accepted" and (
    (e["requester_id"] == uid and not e["requester_confirmed"]) or (e["provider_id"] == uid and not e["provider_confirmed"]))]
if waiting or todo:
    msg = []
    if waiting:
        msg.append(f"📬 **{len(waiting)}** request(s) waiting for your answer")
    if todo:
        msg.append(f"✅ **{len(todo)}** exchange(s) to confirm when done")
    st.warning(" · ".join(msg))
    st.page_link("views/my_exchanges.py", label="Open My Exchanges →", icon="🤝")

# ---------- quick start ----------
steps = [
    ("Add a skill you can offer or want", bool(get_skills(uid)), "views/profile.py"),
    ("Post a favor or a learning session", bool(get_user_listings(uid)), "views/post.py"),
    ("Send or receive a request", bool(exs), "views/explore.py"),
    ("Complete your first exchange", any(e["status"] == "completed" for e in exs), "views/my_exchanges.py"),
]
done_n = sum(d for _, d, _ in steps)
if done_n < len(steps):
    with st.expander(f"🚀 Quick start: {done_n}/{len(steps)} done", expanded=True):
        st.progress(done_n / len(steps))
        for label, done, page in steps:
            a, b = st.columns([4, 1])
            a.markdown(f"{'✅' if done else '⬜'} {'~~' + label + '~~' if done else label}")
            if not done:
                b.page_link(page, label="Go →")

# ---------- suggestions ----------
skills = get_skills(uid)
wanted = " ".join(s["skill_name"] for s in skills if s["skill_type"] == "wanted")
offered = " ".join(s["skill_name"] for s in skills if s["skill_type"] == "offered")
st.subheader("✨ Picked for you")
recs = smart_matches(user, wanted, limit=3) if wanted else []
if recs:
    for item in recs:
        listing_card(item, user, "home_rec", show_score=True)
elif wanted:
    st.write("No matches for the skills you want yet. Try the ask bar above with other words.")
else:
    st.write("Add skills you **want** on your Profile and we'll suggest helpers and teachers here.")

st.subheader("🙌 People you could help")
asks = smart_matches(user, offered, listing_type="request", limit=3) if offered else []
if asks:
    for item in asks:
        listing_card(item, user, "home_ask", show_score=True)
elif offered:
    st.write("No open requests match your skills right now. Check **Find Help → Browse → Requests**.")
else:
    st.write("Add skills you **offer** on your Profile to see who needs you.")
