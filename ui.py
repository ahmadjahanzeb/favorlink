"""Shared UI helpers for FavorLink pages."""
import streamlit as st

from auth import get_user, level_for
from database import FAVOR_TIERS
from exchanges import ExchangeError, request_exchange
from security import safe_dict


def require_user():
    user = get_user(st.session_state.get("user_id"))
    if not user:
        st.stop()
    return user


def kind_label(item):
    return "🎓 Learning session" if item["kind"] == "session" else "🤝 Favor"


def listing_card(item, user, key_prefix, show_score=False, preview=False):
    item = safe_dict(item)
    is_offer = item["listing_type"] == "offer"
    is_session = item["kind"] == "session"
    with st.container(border=True, key=f"card_{'ses' if item['kind'] == 'session' else 'fav'}_{key_prefix}_{item.get('id', 'pv')}"):
        top, side = st.columns([4, 1.25], vertical_alignment="center")
        with top:
            cls = "fl-session" if is_session else "fl-favor"
            what = ("Teaching" if is_offer else "Wants to learn") if is_session else ("Offering" if is_offer else "Needs help")
            badges = (f"<span class='fl-badge {cls}'>{kind_label(item)}</span>"
                      f"<span class='fl-badge'>{what}</span><span class='fl-badge fl-cat'>{item['category']}</span>")
            if item.get("urgent"):
                badges += "<span class='fl-badge fl-urgent'>🔥 Urgent</span>"
            st.markdown(badges, unsafe_allow_html=True)
            st.markdown(f"**{item['title']}**")
            if item.get("description"):
                st.caption(item["description"])
            extra = ""
            if is_session:
                extra = f" · ⏱️ {item['duration_min']} min · {item.get('mode') or 'Online'}"
            elif item.get("needed_by"):
                extra = f" · 🗓️ {item['needed_by']}"
            st.write(f"👤 {item['owner_name']} · 📍 {item['owner_location'] or '—'}{extra}")
            rating = f" · ⭐ {item['owner_rating']}" if item.get("owner_rating") else ""
            st.caption(level_for(item.get("owner_helped") or 0) + rating)
            if show_score:
                st.progress(item["score"] / 100, text=f"Match score: **{item['score']}/100**")
                if item["reasons"]:
                    st.caption("Why: " + " · ".join(item["reasons"]))
        with side, st.container(key=f"stub_{'ses' if is_session else 'fav'}_{key_prefix}_{item.get('id', 'pv')}"):
            help_txt = f"{item['duration_min']}-minute session" if is_session else FAVOR_TIERS[item["credit_cost"]]
            st.metric("🪙 Credits", item["credit_cost"], help=help_txt)
            if is_session:
                action = "Book" if is_offer else "Teach"
            else:
                action = "Request" if is_offer else "Help"
            if preview:
                st.button(action, key=f"{key_prefix}_pv", disabled=True, width="stretch")
                return
            with st.popover(action, width="stretch"):
                if not is_offer:
                    st.caption(f"You'll earn {item['credit_cost']} credits when it's done and confirmed.")
                msg = st.text_area("Message (optional)", key=f"{key_prefix}_msg_{item['id']}",
                                   placeholder="When are you free? Any details?")
                if st.button("Send", key=f"{key_prefix}_send_{item['id']}", type="primary"):
                    try:
                        request_exchange(item["id"], user["id"], msg)
                        st.session_state.flash = "Sent! Track it in My Exchanges."
                        st.rerun()
                    except ExchangeError as e:
                        st.error(str(e))
