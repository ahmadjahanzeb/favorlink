from collections import Counter

import html
from datetime import datetime

import streamlit as st

from exchanges import learning_passport
from security import safe_dict
from ui import require_user

user = require_user()
st.title("🎓 Learning Passport")
st.markdown("<p class='fl-sub'>Every stamp is a <span class='fl-hl'>verified</span> session: the learner entered "
            "the teacher's code and wrote what they learned.</p>", unsafe_allow_html=True)

raw_learned, raw_taught = learning_passport(user["id"])


def short(title, n=20):
    if len(title) <= n:
        return title
    cut = title[:n].rsplit(" ", 1)[0]
    return cut + "…"


def stamps_html(rows, who_key, empty_label):
    colors, rots = ["mint", "sun", "coral"], ["-7deg", "5deg", "-3deg", "8deg", "-5deg", "3deg"]
    parts = []
    for i, s in enumerate(rows):
        try:
            day = datetime.fromisoformat(str(s["date"])[:19]).strftime("%d %b")
        except ValueError:
            day = str(s["date"])[:10]
        parts.append(f"<div class='fl-stamp {colors[i % 3]}' style='--rot:{rots[i % 6]};animation-delay:{i * .12:.2f}s'>"
                     f"<b>{html.escape(short(s['title']))}</b>{s['duration_min'] or ''} min<br>"
                     f"{html.escape(s[who_key])}<br>{day}</div>")
    parts.append(f"<div class='fl-stamp empty' style='--rot:-2deg'><b>Next?</b>{empty_label}</div>")
    return "<div class='fl-passport'><div class='fl-stamps'>" + "".join(parts) + "</div></div>"


learned = [safe_dict(s) for s in raw_learned]
taught = [safe_dict(s) for s in raw_taught]
a, b, c = st.columns(3)
a.metric("Sessions learned", len(learned))
b.metric("Minutes learned", sum(s["duration_min"] or 0 for s in learned))
c.metric("Sessions taught", len(taught))

t1, t2 = st.tabs(["📘 What I learned", "🧑‍🏫 What I taught"])
with t1:
    st.markdown(stamps_html(raw_learned, "teacher", "book a<br>lesson"), unsafe_allow_html=True)
    st.write("")
    if not learned:
        st.write("No verified sessions yet. Book one in **Find Help** → Learning sessions.")
    else:
        top = Counter(s["category"] for s in learned).most_common(3)
        st.write("**Top areas:** " + " · ".join(f"{c} ({n})" for c, n in top))
    for s in learned:
        with st.container(border=True, key=f"card_learn_{s['id']}"):
            st.markdown(f"✅ **{s['title']}** · {s['category']} · {s['duration_min']} min · with **{s['teacher']}**")
            st.caption(f"💡 “{s['takeaway']}” · {s['date'][:10]}")
with t2:
    st.markdown(stamps_html(raw_taught, "learner", "teach a<br>session"), unsafe_allow_html=True)
    st.write("")
    if not taught:
        st.write("You haven't taught a session yet. Post one in **Post** → Learning session.")
    for s in taught:
        with st.container(border=True, key=f"card_teach_{s['id']}"):
            stars = f" · {'⭐' * s['rating']}" if s["rating"] else ""
            st.markdown(f"✅ **{s['title']}** · taught **{s['learner']}** · {s['duration_min']} min{stars}")
            if s["takeaway"]:
                st.caption(f"Learner's takeaway: “{s['takeaway']}”")
