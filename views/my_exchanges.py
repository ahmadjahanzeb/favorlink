import streamlit as st

from exchanges import (MIN_TAKEAWAY, ExchangeError, add_review, cancel_exchange, confirm_completion,
                       get_user_exchanges, respond_to_exchange)
from security import safe_dict
from ui import require_user

user = require_user()
uid = user["id"]
st.title("🤝 My Exchanges")

STATUS_ICON = {"pending": "⏳", "accepted": "🔒", "completed": "✅", "rejected": "❌", "cancelled": "🚫"}


def act(fn, *args, ok_msg, **kwargs):
    try:
        result = fn(*args, **kwargs)
        if result == "completed":
            st.session_state.coin = True
            ok_msg = "🎉 Completed! Credits have been paid."
        st.session_state.flash = ok_msg
        st.rerun()
    except ExchangeError as e:
        st.error(str(e))


def render(e):
    e = safe_dict(e)
    me_req = e["requester_id"] == uid
    other = e["provider_name"] if me_req else e["requester_name"]
    session = e["kind"] == "session"
    if session:
        role = f"You learn from **{other}**" if me_req else f"You teach **{other}**"
        icon = "🎓"
    else:
        role = f"**{other}** helps you" if me_req else f"You help **{other}**"
        icon = "🤝"
    state = {"accepted": "held", "completed": "done"}.get(e["status"], "")
    stub_label = {"pending": "Asked", "accepted": "Held 🔒", "completed": "Paid ✅", "rejected": "Declined",
                  "cancelled": "Cancelled"}[e["status"]]
    with st.container(border=True, key=f"card_ex{state}_{e['id']}"):
        main, stub = st.columns([4, 1.1])
        with stub, st.container(key=f"stub_ex{state}_{e['id']}"):
            st.markdown(f"<div class='fl-stubtxt'>{stub_label}</div><div class='fl-stubnum'>🪙 {e['agreed_credits']}</div>"
                        f"<div class='fl-stubtxt'>credits</div>", unsafe_allow_html=True)
        with main:
            st.markdown(f"{STATUS_ICON[e['status']]} {icon} **{e['title']}** — {role} · "
                        f"**{e['agreed_credits']} credits** · _{e['status']}_")
            if e["message"]:
                st.caption(f"💬 “{e['message']}”")

            if e["status"] == "pending":
                if e["listing_owner_id"] == uid:
                    st.write("Waiting for **your** answer.")
                    if me_req:
                        st.caption(f"Accepting holds {e['agreed_credits']} credits from your wallet until it's done.")
                    c1, c2, _ = st.columns([1, 1, 3])
                    if c1.button("Accept", key=f"acc{e['id']}", type="primary"):
                        act(respond_to_exchange, e["id"], uid, True, ok_msg="Accepted! Credits are now held safely.")
                    if c2.button("Reject", key=f"rej{e['id']}"):
                        act(respond_to_exchange, e["id"], uid, False, ok_msg="Request rejected.")
                else:
                    st.write(f"Waiting for {other} to respond.")
                    if st.button("Cancel request", key=f"can{e['id']}"):
                        act(cancel_exchange, e["id"], uid, ok_msg="Request cancelled.")

            elif e["status"] == "accepted":
                mine = e["requester_confirmed"] if me_req else e["provider_confirmed"]
                theirs = e["provider_confirmed"] if me_req else e["requester_confirmed"]
                st.write(f"🔒 {e['agreed_credits']} credits are held and go to **{e['provider_name']}** "
                         "when both of you confirm.")
                st.caption(f"You: {'✅ confirmed' if mine else '⬜ not yet'} · {other}: {'✅ confirmed' if theirs else '⬜ not yet'}")

                if session and not me_req:
                    st.markdown(f"#### 🔐 Session code: `{e['session_code']}`")
                    st.caption("Tell this code to your learner at the **end** of the session. "
                               "They need it to verify the session.")
                if not mine:
                    if session and me_req:
                        with st.form(f"verify{e['id']}"):
                            st.write("**Verify your session**")
                            code = st.text_input("4-digit code from your teacher", max_chars=4)
                            take = st.text_area("What did you learn? (one or two lines)",
                                                placeholder=f"At least {MIN_TAKEAWAY} characters")
                            if st.form_submit_button("Verify & complete", type="primary"):
                                act(confirm_completion, e["id"], uid, code=code, takeaway=take,
                                    ok_msg="Session verified! Waiting for your teacher to confirm.")
                    else:
                        label = "Mark session delivered" if session else "Mark as done"
                        if st.button(label, key=f"done{e['id']}", type="primary"):
                            act(confirm_completion, e["id"], uid, ok_msg="Confirmed! Credits move once both confirm.")
                if st.button("Cancel & refund", key=f"ref{e['id']}"):
                    act(cancel_exchange, e["id"], uid, ok_msg="Cancelled. Credits refunded to the requester.")

            elif e["status"] == "completed":
                if session and e.get("takeaway"):
                    st.caption(f"🎓 Verified · Learned: “{e['takeaway']}”")
                if not e["i_reviewed"]:
                    with st.expander(f"⭐ Rate {other}"):
                        with st.form(f"rev{e['id']}"):
                            rating = st.feedback("stars", key=f"stars{e['id']}")
                            comment = st.text_input("Comment", key=f"com{e['id']}")
                            if st.form_submit_button("Submit review"):
                                if rating is None:
                                    st.error("Pick a star rating.")
                                else:
                                    act(add_review, e["id"], uid, rating + 1, comment, ok_msg="Thanks for your review!")


exs = get_user_exchanges(uid)
open_ex = [e for e in exs if e["status"] in ("pending", "accepted")]
closed_ex = [e for e in exs if e["status"] not in ("pending", "accepted")]
t1, t2 = st.tabs([f"Active ({len(open_ex)})", f"History ({len(closed_ex)})"])
with t1:
    if not open_ex:
        st.write("Nothing active. Find help or post something to get started!")
    for e in open_ex:
        render(e)
with t2:
    if not closed_ex:
        st.write("Nothing here yet.")
    for e in closed_ex:
        render(e)
