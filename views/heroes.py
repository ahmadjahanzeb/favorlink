import streamlit as st

from auth import LEVELS, community_stats, leaderboard
from security import safe_dict
from ui import require_user

user = require_user()
st.title("🏆 Community Heroes")
st.caption("People who helped or taught the most. Every completed favor or session counts.")

s = community_stats()
a, b, c = st.columns(3)
a.metric("Members", s["members"])
b.metric("Favors & sessions done", s["favors"])
c.metric("Credits circulated", s["credits"])

city = st.text_input("Filter by city (optional)", value="")
rows = [safe_dict(r) for r in leaderboard(city or None)]
if not rows:
    st.write("No heroes here yet. Be the first!")
for i, r in enumerate(rows, 1):
    medal = {1: "🥇", 2: "🥈", 3: "🥉"}.get(i, f"#{i}")
    with st.container(border=True, key=f"card_hero_{i}"):
        x, y = st.columns([4, 1])
        rating = f" · ⭐ {r['rating']}" if r["rating"] else ""
        x.markdown(f"{medal} **{r['name']}** · 📍 {r['location'] or '—'} · {r['level']}{rating}")
        y.metric("Helped", r["favors_done"])

with st.expander("How trust levels work"):
    for need, name in reversed(LEVELS):
        st.write(f"{name}: {need}+ completed favors or sessions")
