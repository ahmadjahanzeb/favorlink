import streamlit as st

from database import CATEGORIES
from matching import manual_search, smart_matches
from ui import listing_card, require_user

user = require_user()
st.title("🔎 Find Help")
st.caption(f"You have **{user['credits']}** credits to spend.")

KINDS = {"Everything": None, "🤝 Favors": "favor", "🎓 Learning sessions": "session"}
EXAMPLES = ["learn coding", "spoken english", "sofa shifting", "laptop slow", "dawai pickup", "poster design",
            "roti banana"]

VIEWS = {"smart": "✨ Smart match", "browse": "🗂️ Browse & filter"}
if st.session_state.get("explore_tab") not in VIEWS:
    st.session_state["explore_tab"] = "smart"
view = st.segmented_control("View", list(VIEWS), format_func=VIEWS.get, key="explore_tab",
                            label_visibility="collapsed") or "smart"


if view == "smart":
    st.write("Type what you need, or tap an example. Results update as you type. English or Roman Urdu both work.")
    q = st.text_input("What do you need?", placeholder="e.g. I want to learn coding", key="smart_q")
    chip = st.pills("Try:", EXAMPLES, key="smart_chip")
    kind = st.segmented_control("Type", list(KINDS), default="Everything", key="smart_kind")
    query = q or chip or ""
    if query:
        results = smart_matches(user, query, kind=KINDS[kind or "Everything"])
        if results:
            st.success(f"**{len(results)}** match(es) for “{query}”, best first.")
            for item in results:
                listing_card(item, user, "smart", show_score=True)
        else:
            st.info("No good matches yet. Try other words, or **Post** what you need so others can find you.")
    else:
        st.caption("👆 Start typing or tap an example above.")

if view == "browse":
    kind2 = st.segmented_control("Type", list(KINDS), default="Everything", key="bkind")
    show = st.segmented_control("Show", ["Offers", "Requests (people who need help)"], default="Offers", key="bshow")
    cats = st.pills("Categories (tap to filter)", CATEGORIES, selection_mode="multi", key="bcats")
    f1, f3, f4 = st.columns([2, 1.2, 1.2])
    kw = f1.text_input("Keyword", placeholder="python, sofa, poster…")
    loc = f3.text_input("City")
    max_cost = f4.slider("Max credits", 1, 5, 5)
    items = manual_search(user["id"], kw, None, loc, max_cost,
                          "offer" if (show or "Offers") == "Offers" else "request", KINDS[kind2 or "Everything"])
    if cats:
        items = [i for i in items if i["category"] in cats]
    st.caption(f"{len(items)} result(s)")
    if not items:
        st.info("Nothing matches these filters. Try removing a filter.")
    for item in items:
        listing_card(item, user, "browse")
