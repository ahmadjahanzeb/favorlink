"""FavorLink — swap favors and knowledge, no money needed. Run with:  streamlit run app.py"""
import secrets
import time

from pathlib import Path

import streamlit as st

# ---- friendly check: tell the owner exactly which file is missing from GitHub ----
_HERE = Path(__file__).parent
_NEEDED = ["auth.py", "community.py", "database.py", "exchanges.py", "listings.py", "mailer.py", "matching.py",
           "security.py", "style.py", "ui.py"] + [f"views/{n}.py" for n in
                                                  ("home", "explore", "post", "my_exchanges", "passport", "heroes", "profile")]
_missing = [n for n in _NEEDED if not (_HERE / n).exists()]
if _missing:
    st.error("⚠️ Some files are missing from the GitHub repository, so the app can't start:\n\n" +
             "\n".join(f"- `{n}`" for n in _missing) +
             "\n\nUpload them next to `app.py` (files in `views/` go inside the `views` folder), then reboot the app.")
    st.stop()

import mailer
import style
from community import activity_feed
from auth import (community_stats, demo_login, get_user, login_user, register_user, reset_password,
                  send_code, verify_email)
from database import DEMO_PASSWORD, init_db
from security import (SESSION_IDLE_MINUTES, city_problem, email_problem, make_token, name_problem, new_challenge,
                      password_checks, password_problems, password_strength, read_token, seconds_until_resend)

st.set_page_config(page_title="FavorLink", page_icon="🔗", layout="wide")


@st.cache_resource
def _setup():
    init_db()  # creates tables + demo data once per server start
    return True


@st.cache_resource
def _server_secret():
    try:  # a fixed secret in Streamlit secrets keeps people logged in across restarts
        return st.secrets["app"]["secret_key"]
    except Exception:
        return secrets.token_hex(32)


_setup()
style.apply()


# ---------------- session helpers ----------------
def start_session(user, msg):
    st.session_state.clear()
    st.session_state.user_id = user["id"]
    st.session_state.last_active = time.time()
    st.session_state.flash = msg


def end_session(msg=None):
    st.session_state.clear()
    st.query_params.clear()
    if msg:
        st.session_state.flash_warn = msg


def restore_and_check_session():
    """Refresh-safe login via a signed, expiring token; auto log-out after inactivity."""
    if "user_id" not in st.session_state:
        uid = read_token(_server_secret(), st.query_params.get("s", ""))
        if uid:
            st.session_state.user_id = uid
            st.session_state.last_active = time.time()
    if "user_id" in st.session_state:
        if time.time() - st.session_state.get("last_active", 0) > SESSION_IDLE_MINUTES * 60:
            end_session(f"You were logged out after {SESSION_IDLE_MINUTES} minutes of inactivity.")
            return
        st.session_state.last_active = time.time()


def go(view, **kw):
    st.session_state.auth_view = view
    st.session_state.update(kw)
    st.rerun()


# ---------------- auth screens ----------------
def topbar():
    st.markdown("""
    <div style="display:flex;align-items:center;justify-content:space-between;background:#fff;border:2px solid #1B1B1B;
                border-radius:22px;box-shadow:5px 5px 0 #1B1B1B;padding:.6rem 1.1rem;margin-bottom:1.4rem">
      <div style="display:flex;align-items:center;gap:.6rem;font-weight:900;font-size:1.35rem">
        <span style="width:38px;height:38px;border-radius:50%;background:#12B886;border:2px solid #1B1B1B;display:inline-flex;
                     align-items:center;justify-content:center;color:#fff;font-size:1.2rem">∞</span>FavorLink</div>
      <div style="font-weight:800;color:#5B6B64;font-size:.95rem">🔒 Verified members · 🪙 credits, not cash</div>
    </div>""", unsafe_allow_html=True)


def hero():
    left, right = st.columns([1.15, 0.85], gap="large", vertical_alignment="center")
    with left:
        st.markdown("""<div class="sb-eyebrow">No money needed</div>
        <div class="sb-h1">Help a little.<br><span class="hl">Learn a lot.</span></div>
        <div class="sb-lead">Do favors, teach what you know, and earn credits you can spend with anyone.</div>""",
                    unsafe_allow_html=True)
        st.write("")
        a, b = st.columns(2, gap="medium")
        if a.button("Join free →", key="tile_join", width="stretch"):
            go("signup", auth_focus=True)
        if b.button("Try the demo →", key="tile_demo", width="stretch"):
            user = demo_login("ahmed@demo.com")
            if user:
                start_session(user, "You're in the demo as Ahmed. Have a look around!")
                st.rerun()
    with right:
        stats = community_stats()
        st.markdown(style.hands_art("No money needed", f"{stats['members']} verified members"), unsafe_allow_html=True)
    st.write("")
    st.markdown(style.live_strip(activity_feed()), unsafe_allow_html=True)
    st.markdown(style.steps_html(), unsafe_allow_html=True)


def demo_box():
    with st.container(border=True, key="card_demo"):
        st.markdown("#### ⚡ Try it in one click")
        st.caption("Jump into a ready-made account. Nothing to type.")
        demo = {"🎓 Ahmed · wants to learn Python": "ahmed@demo.com", "🧑‍🏫 Ali · teaches Python": "ali@demo.com",
                "💪 Hamza · helps with lifting": "hamza@demo.com"}
        for label, email in demo.items():
            if st.button(label, width="stretch", key=f"demo_{email}"):
                user = demo_login(email)
                if user:
                    start_session(user, f"Logged in as {user['name']}. Have a look around!")
                    st.rerun()
        st.caption(f"Or log in with any demo email and the password `{DEMO_PASSWORD}`.")
        st.markdown("""<div style="margin-top:.6rem;font-size:.9rem;line-height:1.9">
          🔐 Strong password rules<br>📧 Email verified with a one-time code<br>
          🚫 Account locks after 5 wrong tries<br>⏱️ Auto log-out after 30 min</div>""", unsafe_allow_html=True)


def password_rules_view(pw, name, email):
    score, label = password_strength(pw, name, email)
    st.progress(score / 100, text=f"Password strength: **{label}**" if pw else "Password strength")
    # once something is typed, unmet rules turn red so it's obvious what's missing
    rows = "".join(f"<div class='fl-rule {'fl-ok' if ok else ('fl-bad' if pw else 'fl-no')}'>"
                   f"{'✔' if ok else ('✖' if pw else '○')} {rule}</div>"
                   for rule, ok in password_checks(pw, name, email))
    st.markdown(rows, unsafe_allow_html=True)
    return score == 100


def login_view():
    fails = st.session_state.get("login_fails", 0)
    if fails >= 3 and "challenge" not in st.session_state:
        st.session_state.challenge = new_challenge()
    if err := st.session_state.pop("login_err", None):
        st.error(err)
    with st.form("login"):
        email = st.text_input("Email", placeholder="you@example.com")
        pw = st.text_input("Password", type="password")
        answer = None
        if fails >= 3:
            question, _ = st.session_state.challenge
            answer = st.text_input(f"🤖 Quick human check: {question}", max_chars=3)
        if st.form_submit_button("Log in", type="primary", width="stretch"):
            human_ok = fails < 3 or (answer or "").strip() == st.session_state.challenge[1]
            if not human_ok:
                st.session_state.challenge = new_challenge()
                st.session_state.login_err = "That answer isn't right. Here's a new question."
                st.rerun()
            status, user, msg = "skip", None, ""
            if not email.strip() or not pw:
                st.warning("Please type both your **email** and your **password**, then press Log in.", icon="⚠️")
            elif email_problem(email):
                st.warning(email_problem(email), icon="⚠️")
            else:
                status, user, msg = login_user(email, pw)
            if status in ("bad", "locked"):
                st.session_state.login_fails = fails + 1
                st.session_state.pop("challenge", None)
                if fails + 1 == 3:  # show the human check straight away
                    st.session_state.login_err = msg + " For safety, please also answer the quick human check."
                    st.rerun()
            if status == "ok":
                start_session(user, f"Welcome back, {user['name']}!")
                st.rerun()
            elif status == "unverified":
                ok, info, code = send_code(user["email"], "verify")
                go("verify", pending_email=user["email"], code_info=info, demo_code=code)
            elif status != "skip":
                hint = " Check your email and password, or use **Forgot your password?** below." if status == "bad" else ""
                st.error(msg + hint, icon="✋")
    if st.button("Forgot your password?", type="tertiary"):
        go("forgot", auth_focus=True)


def field_alert(problem):
    """Show a friendly warning right under the field: what's wrong and how to fix it."""
    if problem:
        st.warning(problem, icon="⚠️")


def signup_view():
    st.caption("All fields marked * are required. Press **Enter** after typing in a box to check it.")
    name = st.text_input("Full name *", max_chars=50, placeholder="e.g. Ayesha Khan")
    field_alert(name_problem(name))
    email = st.text_input("Email *", max_chars=120, placeholder="you@gmail.com")
    field_alert(email_problem(email))
    city = st.text_input("City", max_chars=50, placeholder="e.g. Bahawalpur")
    field_alert(city_problem(city))
    pw = st.text_input("Password *", type="password", max_chars=128,
                       help="At least 8 characters, with a capital letter, a small letter and a symbol.")
    password_rules_view(pw, name, email)
    tips = password_problems(pw) if pw else []
    if tips:
        st.warning("**Your password needs a small fix:**\n\n" + "\n".join(f"- {t}" for t in tips), icon="🔐")
    pw2 = st.text_input("Confirm password *", type="password", max_chars=128)
    if pw2:
        if pw == pw2:
            st.markdown("<div class='fl-rule fl-ok'>✔ Passwords match</div>", unsafe_allow_html=True)
        else:
            field_alert("The two passwords don't match. Type exactly the same password again in **Confirm password**.")
    agree = st.checkbox("I agree to be respectful, honest about my skills and to keep people's details private.")
    if st.button("Create account", type="primary", width="stretch"):
        problems = []
        if not name.strip():
            problems.append("**Full name:** type your name, for example *Ayesha Khan*.")
        elif name_problem(name):
            problems.append("**Full name:** " + name_problem(name))
        if not email.strip():
            problems.append("**Email:** type your email, for example *name@gmail.com*.")
        elif email_problem(email):
            problems.append("**Email:** " + email_problem(email))
        if city_problem(city):
            problems.append("**City:** " + city_problem(city))
        if not pw:
            problems.append("**Password:** choose a password with 8+ characters, a capital letter, a small letter and a symbol.")
        elif tips:
            problems.append("**Password:** " + " ".join(tips))
        if pw and not pw2:
            problems.append("**Confirm password:** type your password a second time.")
        elif pw and pw != pw2:
            problems.append("**Confirm password:** it doesn't match. Type exactly the same password again.")
        if not agree:
            problems.append("**Agreement:** tick the box above the button.")
        if problems:
            st.error("**Almost there! Please fix these and try again:**\n\n" + "\n".join(f"- {p}" for p in problems),
                     icon="✋")
        else:
            with st.spinner("Creating your account…"):
                ok, msg = register_user(name, email, pw, city, confirm=pw2)
                if ok:
                    sent, info, code = send_code(email, "verify")
            if ok:
                go("verify", pending_email=email.strip().lower(), code_info=info, demo_code=code)
            st.error(msg, icon="✋")
    st.caption("💡 Example of a good password: `Blue#Mango` or `Sunny@Days`")


def verify_view():
    email = st.session_state.get("pending_email", "")
    st.markdown("### 📧 Verify your email")
    st.write(f"We sent a 6-digit code to **{email}**. It expires in 10 minutes.")
    if st.session_state.get("code_info"):
        st.info(st.session_state.code_info)
    if st.session_state.get("demo_code"):
        st.markdown(f"<div class='fl-code'>{st.session_state.demo_code}</div>", unsafe_allow_html=True)
    with st.form("verify"):
        code = st.text_input("Verification code", max_chars=6, placeholder="123456")
        if st.form_submit_button("Verify email", type="primary", width="stretch"):
            ok, msg, user = verify_email(email, code)
            if ok:
                start_session(user, msg)
                st.session_state.celebrate = True
                st.rerun()
            st.error(msg)
    wait = seconds_until_resend(email, "verify")
    a, b = st.columns(2)
    if a.button(f"Resend code{f' ({wait}s)' if wait else ''}", disabled=wait > 0, width="stretch"):
        ok, info, code = send_code(email, "verify")
        go("verify", code_info=info, demo_code=code)
    if b.button("Use another email", width="stretch"):
        go("signup", pending_email=None, demo_code=None, code_info=None)


def forgot_view():
    st.markdown("### 🔑 Reset your password")
    st.write("Enter your account email and we'll send you a 6-digit code.")
    with st.form("forgot"):
        email = st.text_input("Email")
        if st.form_submit_button("Send reset code", type="primary", width="stretch"):
            ok, info, code = send_code(email, "reset")
            if ok:
                go("reset", pending_email=email.strip().lower(), code_info=info, demo_code=code)
            st.error(info)
    if st.button("← Back to log in", type="tertiary"):
        go("login")


def reset_view():
    email = st.session_state.get("pending_email", "")
    st.markdown("### 🔑 Choose a new password")
    if st.session_state.get("code_info"):
        st.info(st.session_state.code_info)
    if st.session_state.get("demo_code"):
        st.markdown(f"<div class='fl-code'>{st.session_state.demo_code}</div>", unsafe_allow_html=True)
    code = st.text_input("6-digit code", max_chars=6)
    pw = st.text_input("New password", type="password", max_chars=128)
    password_rules_view(pw, "", email)
    if pw and password_problems(pw):
        st.warning("**Your password needs a small fix:**\n\n" + "\n".join(f"- {t}" for t in password_problems(pw)), icon="🔐")
    pw2 = st.text_input("Confirm new password", type="password", max_chars=128)
    if pw2 and pw != pw2:
        field_alert("The two passwords don't match. Type exactly the same password again.")
    if st.button("Change password", type="primary", width="stretch"):
        ok, msg = reset_password(email, code, pw, pw2)
        if ok:
            st.session_state.flash = msg
            go("login", pending_email=None, demo_code=None, code_info=None)
        st.error(msg)
    if st.button("← Back to log in", type="tertiary"):
        go("login")


def auth_section(focused):
    with st.container(key="join_form"):
        if focused:
            if st.button("← Back to home", type="tertiary", key="back_home"):
                st.session_state.auth_focus = False
                go("login", pending_email=None, demo_code=None, code_info=None)
            st.markdown("<h3>👋 Join FavorLink or log in</h3>", unsafe_allow_html=True)
        else:
            st.markdown("<h3 style='margin-top:1.2rem'>👋 Log in or join FavorLink</h3>", unsafe_allow_html=True)
    left, right = st.columns([1.15, 0.85], gap="large")
    with left:
        view = st.session_state.get("auth_view", "login")
        with st.container(border=True, key="card_auth"):
            if view in ("login", "signup"):
                choice = st.segmented_control("Account", ["Log in", "Sign up"], default="Log in" if view == "login" else "Sign up",
                                              key=f"auth_switch_{view}", label_visibility="collapsed", width="stretch")
                if choice and choice.lower().replace(" ", "") != view:
                    go("login" if choice == "Log in" else "signup", auth_focus=True)
                if view == "login":
                    login_view()
                else:
                    signup_view()
            elif view == "verify":
                verify_view()
            elif view == "forgot":
                forgot_view()
            elif view == "reset":
                reset_view()
        if not mailer.email_enabled():
            st.caption("ℹ️ Email sending is in demo mode: verification codes are shown on screen.")
    with right:
        demo_box()


def auth_page():
    topbar()
    # After "Join free" (or any step like verify / reset), show the form FIRST, right under the top bar,
    # so nobody has to scroll to find it.
    focused = st.session_state.get("auth_focus") or st.session_state.get("auth_view", "login") != "login"
    if focused:
        auth_section(focused=True)
        st.divider()
        hero()
    else:
        hero()
        st.write("")
        auth_section(focused=False)


# ---------------- main ----------------
restore_and_check_session()
user = get_user(st.session_state.get("user_id"))
if user and not user["email_verified"]:
    user = None
    st.session_state.pop("user_id", None)

if not user:
    st.session_state.pop("user_id", None)
    st.query_params.clear()
    pg = st.navigation([st.Page(auth_page, title="Welcome", icon="🔗")], position="hidden")
else:
    st.query_params["s"] = make_token(_server_secret(), user["id"])
    pg = st.navigation([
        st.Page("views/home.py", title="Home", icon="🏠", default=True),
        st.Page("views/explore.py", title="Find Help", icon="🔎"),
        st.Page("views/post.py", title="Post", icon="➕"),
        st.Page("views/my_exchanges.py", title="My Exchanges", icon="🤝"),
        st.Page("views/passport.py", title="Learning Passport", icon="🎓"),
        st.Page("views/heroes.py", title="Community Heroes", icon="🏆"),
        st.Page("views/profile.py", title="Profile & Security", icon="👤"),
    ])
    with st.sidebar:
        st.markdown(f"### 👋 {user['name']}")
        st.caption("✅ Verified email")
        st.metric("Your credits", user["credits"])
        from exchanges import get_user_exchanges
        _ex = get_user_exchanges(user["id"])
        _todo = sum(1 for e in _ex if (e["status"] == "pending" and e["listing_owner_id"] == user["id"]) or (
            e["status"] == "accepted" and ((e["requester_id"] == user["id"] and not e["requester_confirmed"]) or
                                           (e["provider_id"] == user["id"] and not e["provider_confirmed"]))))
        if _todo:
            st.error(f"🔔 **{_todo}** thing(s) need you")
            st.page_link("views/my_exchanges.py", label="Open My Exchanges", icon="🤝")
        else:
            st.success("🔔 You're all caught up")
        if st.button("Log out", width="stretch"):
            end_session()
            st.session_state.flash = "You've been logged out safely."
            st.rerun()
        st.caption(f"🔒 Auto log-out after {SESSION_IDLE_MINUTES} min of inactivity.")

if msg := st.session_state.pop("flash", None):
    st.toast(msg, icon="✅")
if msg := st.session_state.pop("flash_warn", None):
    st.toast(msg, icon="⚠️")
if st.session_state.pop("celebrate", False):
    st.balloons()
if st.session_state.pop("coin", False):
    style.coin_pop()

pg.run()
