import streamlit as st

from database import FAVOR_CATEGORIES, FAVOR_TIERS, SESSION_CATEGORIES, SESSION_CREDITS
from listings import create_listing, get_user_listings, set_listing_status
from ui import kind_label, listing_card, require_user

user = require_user()
st.title("➕ Post a Favor or a Session")

FIELDS = ["p_kind", "p_type_s", "p_type_f", "p_title", "p_desc", "p_cat", "p_minutes", "p_mode", "p_cost", "p_when", "p_urgent"]

new_tab, mine_tab = st.tabs(["New post", "My posts"])

with new_tab:
    form, preview = st.columns([1.15, 1], gap="large")
    with form:
        kind = st.segmented_control("What kind?", ["🤝 Favor", "🎓 Learning session"], default="🤝 Favor", key="p_kind") or "🤝 Favor"
        is_session = kind == "🎓 Learning session"
        if is_session:
            ltype = st.segmented_control("I want to…", ["Teach", "Learn"], default="Teach", key="p_type_s") or "Teach"
            title = st.text_input("Topic", placeholder="e.g. Python basics in 30 minutes", key="p_title")
        else:
            ltype = st.segmented_control("I want to…", ["Offer help", "Ask for help"], default="Offer help", key="p_type_f") or "Offer help"
            title = st.text_input("Title", placeholder="e.g. Need help moving a sofa", key="p_title")
        desc = st.text_area("Details", placeholder="What exactly? Where? Any requirements?", key="p_desc")
        if is_session:
            cat = st.selectbox("Category", SESSION_CATEGORIES + ["Other"], key="p_cat")
            minutes = st.select_slider("Length", options=list(SESSION_CREDITS), value=30, key="p_minutes",
                                       format_func=lambda m: f"{m} min")
            mode = st.segmented_control("Where", ["Online", "In person"], default="Online", key="p_mode") or "Online"
            cost = SESSION_CREDITS[minutes]
            st.info(f"⏱️ {minutes} minutes = **{cost} credit(s)**. 🔐 Sessions are verified with a code at the end.")
        else:
            cat = st.selectbox("Category", FAVOR_CATEGORIES + ["Other"], key="p_cat")
            cost = st.select_slider("Effort", options=[1, 2, 3, 4, 5], value=2, key="p_cost",
                                    format_func=lambda v: f"{v}")
            st.info(f"💰 **{cost} credit(s)**: {FAVOR_TIERS[cost]}")
            d1, d2 = st.columns(2)
            needed_by = d1.text_input("When (optional)", placeholder="e.g. This Saturday", key="p_when")
            urgent = d2.toggle("🔥 Urgent", key="p_urgent")

        offer = ltype in ("Teach", "Offer help")
        if st.button("Publish", type="primary", width="stretch"):
            if is_session:
                ok, msg = create_listing(user["id"], "session", title, desc, cat, "offer" if offer else "request",
                                         duration_min=minutes, mode=mode)
            else:
                ok, msg = create_listing(user["id"], "favor", title, desc, cat, "offer" if offer else "request",
                                         credit_cost=int(cost), needed_by=needed_by, urgent=urgent)
            if ok:
                for k in FIELDS:
                    st.session_state.pop(k, None)
                st.session_state.flash = msg
                st.rerun()
            st.error(msg)

    with preview:
        st.markdown("##### 👀 Live preview")
        st.caption("This is how others will see your post.")
        item = {
            "kind": "session" if is_session else "favor", "listing_type": "offer" if offer else "request",
            "title": title or "Your title appears here", "description": desc, "category": cat,
            "credit_cost": cost, "urgent": (not is_session) and urgent,
            "needed_by": "" if is_session else needed_by, "duration_min": minutes if is_session else None,
            "mode": mode if is_session else None, "owner_name": user["name"], "owner_location": user["location"],
            "owner_rating": None, "owner_helped": 0,
        }
        listing_card(item, user, "preview", preview=True)

with mine_tab:
    mine = get_user_listings(user["id"])
    if not mine:
        st.write("You haven't posted anything yet.")
    for l in mine:
        with st.container(border=True, key=f"card_mine_{l['id']}"):
            a, b = st.columns([4, 1])
            a.markdown(f"{kind_label(l)} · **{l['title']}** · "
                       f"{'Offer' if l['listing_type'] == 'offer' else 'Request'} · {l['credit_cost']} credits · _{l['status']}_")
            on = b.toggle("Active", value=l["status"] == "active", key=f"tog_{l['id']}")
            if on != (l["status"] == "active"):
                set_listing_status(l["id"], user["id"], "active" if on else "closed")
                st.rerun()
