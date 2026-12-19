import pandas as pd
import streamlit as st

from auth import add_skill, delete_skill, get_rating, get_reviews_for, get_skills, update_profile
from exchanges import get_transactions, wallet_summary
from datetime import datetime, timezone

from auth import change_password
from security import password_strength, recent_events, safe
from ui import require_user

user = require_user()
uid = user["id"]
st.title("👤 Profile & Security")

prof, skills_tab, wallet_tab, reviews_tab, sec_tab = st.tabs(["Profile", "Skills", "Wallet", "Reviews", "🔒 Security"])

with prof:
    avg, n = get_rating(uid)
    from auth import get_reputation
    st.write(f"**Trust level:** {get_reputation(uid)['level']}")
    st.write(f"**Rating:** {'⭐ ' + str(avg) + f' ({n} reviews)' if avg else 'No reviews yet'}")
    with st.form("profile"):
        name = st.text_input("Name", user["name"], max_chars=50)
        loc = st.text_input("City", user["location"] or "", max_chars=50)
        bio = st.text_area("About you", user["bio"] or "", max_chars=300)
        st.caption(f"Email: {user['email']} ✅ verified")
        if st.form_submit_button("Save", type="primary"):
            ok, msg = update_profile(uid, name, loc, bio)
            if ok:
                st.session_state.flash = msg
                st.rerun()
            st.error(msg)

with skills_tab:
    skills = get_skills(uid)
    c1, c2 = st.columns(2)
    for col, stype, label in [(c1, "offered", "🎓 Skills I can offer"), (c2, "wanted", "🌱 Skills I want")]:
        with col:
            st.subheader(label)
            for s in [s for s in skills if s["skill_type"] == stype]:
                a, b = st.columns([4, 1])
                a.write(f"• {safe(s['skill_name'])}" + (f" ({s['proficiency']})" if s["proficiency"] else ""))
                if b.button("✕", key=f"del{s['id']}"):
                    delete_skill(uid, s["id"])
                    st.rerun()
            with st.form(f"add_{stype}", clear_on_submit=True):
                sk = st.text_input("Skill", key=f"sk_{stype}", max_chars=40)
                lvl = st.selectbox("Level", ["Beginner", "Intermediate", "Advanced", "Expert"],
                                   key=f"lvl_{stype}") if stype == "offered" else None
                if st.form_submit_button("Add"):
                    ok, msg = add_skill(uid, sk, stype, lvl)
                    (st.success if ok else st.error)(msg)
                    if ok:
                        st.rerun()

with wallet_tab:
    w = wallet_summary(uid)
    a, b, c = st.columns(3)
    a.metric("Available", w["balance"])
    b.metric("Held in active exchanges", w["reserved"])
    c.metric("Earned by helping", w["earned"])
    if w["ledger_ok"]:
        st.success("✔ Ledger check passed: your balance equals the sum of your transaction history.")
    else:
        st.error("Ledger mismatch! Please contact support.")
    tx = get_transactions(uid)
    if tx:
        labels = {"starter_bonus": "🎁 Welcome bonus", "reserve": "🔒 Held for exchange",
                  "earn": "💰 Earned (helped or taught)", "refund": "↩️ Refund"}
        df = pd.DataFrame(tx)
        hist = df.iloc[::-1].reset_index(drop=True)
        hist["Balance"] = hist["amount"].cumsum()
        hist["Step"] = range(1, len(hist) + 1)
        st.markdown("##### 📈 Your credit balance over time")
        st.area_chart(hist, x="Step", y="Balance", height=220, color="#0F8A5F")
        df["transaction_type"] = df["transaction_type"].map(labels)
        df["title"] = df["title"].fillna("—")
        df = df.rename(columns={"created_at": "When (UTC)", "transaction_type": "Type",
                                "amount": "Credits", "title": "Exchange"})
        st.dataframe(df, hide_index=True, width="stretch")

with reviews_tab:
    revs = get_reviews_for(uid)
    if not revs:
        st.write("No reviews yet.")
    for i, r in enumerate(revs):
        with st.container(border=True, key=f"card_rev_{i}"):
            st.write("⭐" * r["rating"] + f" — **{safe(r['reviewer'])}**")
            if r["comment"]:
                st.caption(safe(r["comment"]))


EVENT_LABELS = {
    "login_success": "✅ Successful log-in", "login_failed": "❌ Wrong password attempt",
    "account_locked": "🔒 Account locked after failed attempts", "login_blocked_locked": "⛔ Log-in blocked (locked)",
    "email_verified": "📧 Email verified", "password_changed": "🔑 Password changed",
    "password_reset": "🔑 Password reset by email", "code_sent_verify": "📨 Verification code sent",
    "code_sent_reset": "📨 Password reset code sent", "account_created": "🎉 Account created",
    "password_change_failed": "⚠️ Failed password change",
}

with sec_tab:
    st.markdown("##### 🛡️ How your account is protected")
    st.markdown(
        "- 🔐 Passwords are stored as **salted scrypt hashes**, never as plain text\n"
        "- 📧 Email ownership is **verified** with a one-time code\n"
        "- 🚫 **5 wrong passwords** lock the account for 15 minutes\n"
        "- ⏱️ You're **logged out automatically** after 30 minutes of inactivity\n"
        "- 🧼 Everything people type is cleaned and length-limited before it's saved or shown")

    st.markdown("##### 🔑 Change password")
    with st.form("change_pw", clear_on_submit=True):
        cur = st.text_input("Current password", type="password", max_chars=128)
        new = st.text_input("New password", type="password", max_chars=128,
                            help="8+ characters with upper and lower case letters, a number and a symbol.")
        new2 = st.text_input("Confirm new password", type="password", max_chars=128)
        if st.form_submit_button("Change password", type="primary"):
            ok, msg = change_password(uid, cur, new, new2)
            if ok:
                st.session_state.flash = msg
                st.rerun()
            st.error(msg)

    st.markdown("##### 🕒 Recent security activity")
    events = recent_events(uid)
    if not events:
        st.caption("No activity recorded yet.")
    for ev in events:
        when = datetime.fromtimestamp(ev["created_at"], tz=timezone.utc).strftime("%d %b %Y, %H:%M UTC")
        st.markdown(f"{EVENT_LABELS.get(ev['event'], ev['event'])} &nbsp;<span class='fl-muted'>· {when}</span>",
                    unsafe_allow_html=True)
    st.caption("Don't recognise something? Change your password right away.")
