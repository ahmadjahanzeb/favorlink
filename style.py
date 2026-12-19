"""FavorLink "Paper & Constellation" design: warm paper, mint + sunshine, night-sky panels,
ticket cards with tear-off stubs, passport stamps and gentle motion."""
import streamlit as st

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Nunito:wght@400;600;700;800;900&display=swap');

:root {
  --paper: #FBF7EE; --paper-2: #F3EEE2; --ink: #1B2A24; --muted: #5B6B64; --line: #E6E0D2;
  --mint: #12B886; --mint-dark: #0B6B4A; --mint-soft: #E3F6EE; --night: #0F2A22; --night-2: #16392E;
  --sun: #FFC93C; --sun-dark: #7A5600; --sun-soft: #FFF4D1; --coral: #FF6B57; --coral-soft: #FFE6E1;
  --sky: #7CC6FE; --sky-soft: #E4F3FF;
  --r: 20px; --ink2: #1B1B1B; --b: 2px solid #1B1B1B;
  --shadow: 5px 5px 0 #1B1B1B; --shadow-up: 7px 8px 0 #1B1B1B; --shadow-sm: 3px 3px 0 #1B1B1B;
}
html, body, .stApp, button, input, textarea, select, [class*="css"] {
  font-family: 'Nunito', 'Segoe UI', system-ui, sans-serif !important;
}
[data-testid="stIconMaterial"], .material-symbols-rounded { font-family: 'Material Symbols Rounded' !important; }
.stApp { background: var(--paper); color: var(--ink); }
.block-container { padding-top: 2rem; max-width: 1120px; }
h1 { font-weight: 900 !important; letter-spacing: -0.02em; color: var(--ink) !important; }
h2, h3, h4, h5 { font-weight: 800 !important; color: var(--ink) !important; }
.fl-hl { background: linear-gradient(transparent 55%, var(--sun) 55%); padding: 0 .15em; border-radius: 3px; }

/* ---------- motion ---------- */
@keyframes flUp { from { opacity: 0; transform: translateY(12px); } to { opacity: 1; transform: none; } }
@keyframes flPop { from { opacity: 0; transform: scale(.96); } to { opacity: 1; transform: none; } }
@keyframes flTear { 0% { transform: none; } 40% { transform: rotate(-4deg) translate(2px,-2px); }
                    100% { transform: rotate(7deg) translate(6px, 8px); opacity: .9; } }
@keyframes flCoin { 0% { transform: translate(-50%, 0) scale(.4); opacity: 0; } 20% { opacity: 1; transform: translate(-50%, -20px) scale(1.15); }
                    80% { opacity: 1; transform: translate(-50%, -110px) scale(1); } 100% { opacity: 0; transform: translate(-50%, -150px) scale(.9); } }
@keyframes flStamp { 0% { transform: scale(1.6) rotate(var(--rot)); opacity: 0; } 70% { transform: scale(.95) rotate(var(--rot)); opacity: 1; }
                     100% { transform: scale(1) rotate(var(--rot)); } }
@keyframes flRing { from { stroke-dasharray: 0 999; } }
@keyframes flTicker { from { transform: translateX(0); } to { transform: translateX(-50%); } }
@keyframes flBlink { 0%,100% { opacity: 1; } 50% { opacity: .3; } }

[data-testid="stMainBlockContainer"] > div > [data-testid="stVerticalBlock"] > div { animation: flUp .45s ease both; }
[data-testid="stMainBlockContainer"] > div > [data-testid="stVerticalBlock"] > div:nth-child(2) { animation-delay: .05s; }
[data-testid="stMainBlockContainer"] > div > [data-testid="stVerticalBlock"] > div:nth-child(3) { animation-delay: .1s; }
[data-testid="stMainBlockContainer"] > div > [data-testid="stVerticalBlock"] > div:nth-child(4) { animation-delay: .15s; }

/* ---------- soft paper cards ---------- */
[class*="st-key-card"] {
  background: #fff; border: var(--b) !important; border-radius: var(--r) !important;
  box-shadow: var(--shadow); transition: transform .18s ease, box-shadow .18s ease; animation: flPop .35s ease both;
}
[class*="st-key-card"]:hover { transform: translate(-2px,-2px); box-shadow: var(--shadow-up); }

/* ---------- ticket cards: a tear-off stub with the credits ---------- */
[class*="st-key-stub"] { border-left: 2.5px dashed #1B1B1B; border-radius: 0 14px 14px 0; padding: .8rem .6rem !important;
  text-align: center; position: relative; transform-origin: top left; min-height: 100%; }
[class*="st-key-stub_fav"] { background: var(--mint-soft); }
[class*="st-key-stub_ses"] { background: var(--sun-soft); }
[class*="st-key-stub_ex"] { background: var(--paper-2); }
[class*="st-key-stub_exheld"] { background: var(--sun-soft); animation: flTear .9s ease .4s forwards; }
[class*="st-key-stub_exdone"] { background: var(--mint-soft); }
[class*="st-key-stub"] [data-testid="stMetric"] { background: transparent; box-shadow: none; border: none; padding: 0; }
[class*="st-key-stub"] [data-testid="stMetricValue"] { font-size: 2rem !important; justify-content: center; }
[class*="st-key-stub"] [data-testid="stMetricLabel"] { justify-content: center; }
.fl-stubtxt { font-size: .75rem; font-weight: 800; color: var(--muted); text-transform: uppercase; letter-spacing: .06em; }
.fl-stubnum { font-size: 2rem; font-weight: 900; line-height: 1.1; }

/* ---------- metrics ---------- */
[data-testid="stMetric"] { background: #fff; border: var(--b); border-radius: 18px; padding: .8rem 1rem; box-shadow: var(--shadow-sm); }
[data-testid="stMetricValue"] { font-weight: 900; color: var(--ink); font-size: clamp(1.5rem, 2.3vw, 2rem) !important; }
[data-testid="stMetricLabel"] p { color: var(--muted); font-weight: 700; }

/* ---------- buttons & inputs ---------- */
.stButton > button, .stFormSubmitButton > button, [data-testid="stPopover"] button {
  border-radius: 14px !important; font-weight: 800 !important; border: var(--b) !important; box-shadow: var(--shadow-sm);
  background: #fff; color: var(--ink2) !important; transition: transform .12s ease, box-shadow .12s ease !important;
}
.stButton > button:hover, .stFormSubmitButton > button:hover, [data-testid="stPopover"] button:hover {
  transform: translate(-1px,-1px); box-shadow: 4px 4px 0 #1B1B1B; }
.stButton > button:active, .stFormSubmitButton > button:active { transform: translate(3px,3px); box-shadow: 0 0 0 #1B1B1B; }
.stButton > button:disabled { box-shadow: none; opacity: .5; }
button[kind="tertiary"] { border: none !important; box-shadow: none !important; background: transparent !important; text-decoration: underline; }
button[kind="primary"], button[kind="primaryFormSubmit"] { background: var(--mint) !important; color: #fff !important; }
button[kind="primary"]:hover, button[kind="primaryFormSubmit"]:hover { background: var(--mint-dark) !important; }
[data-testid="stTextInputRootElement"], .stTextArea textarea, [data-baseweb="select"] > div { border-radius: 14px !important; background: #fff !important; border: 2px solid #1B1B1B !important; }
[data-testid="stTextInputRootElement"]:focus-within { box-shadow: 0 0 0 3px rgba(18,184,134,.2) !important; }
[data-testid="stTab"] { font-weight: 800; }
section[data-testid="stSidebar"] { background: var(--paper-2); border-right: 1px solid var(--line); }
section[data-testid="stSidebar"] [data-testid="stMetric"] { background: var(--sun); }

/* ---------- night-sky panel ---------- */
.fl-night { overflow: hidden; background: radial-gradient(120% 140% at 85% 10%, var(--night-2) 0%, var(--night) 60%);
  border-radius: 24px; padding: 1.4rem 1.5rem; color: #fff; display: grid; grid-template-columns: minmax(0,1.05fr) minmax(0,1fr);
  gap: 1rem; align-items: center; box-shadow: 0 16px 40px rgba(15,42,34,.25); animation: flUp .6s ease both; }
.fl-night .hello { color: #9FE1CB; font-weight: 700; font-size: .92rem; margin: 0; }
.fl-night h1, .fl-night .big { color: #fff !important; font-size: 2rem; line-height: 1.15; font-weight: 900; margin: .3rem 0 .4rem; }
.fl-night .big .sun { color: var(--sun); }
.fl-night p { color: rgba(255,255,255,.85); margin: 0; }
.fl-night .legend { font-size: .78rem; color: #9FE1CB; margin-top: .6rem; }
.fl-night .legend i { display: inline-block; width: 9px; height: 9px; border-radius: 50%; margin: 0 4px 0 10px; vertical-align: middle; }
@media (max-width: 760px) { .fl-night { grid-template-columns: 1fr; } .fl-night .big { font-size: 1.6rem; } }

/* ---------- ask bar ---------- */
.st-key-askbar { background: #fff; border-radius: 22px; padding: .35rem .5rem .35rem 1rem !important; box-shadow: var(--shadow);
  border: var(--b); }
.st-key-askbar [data-testid="stTextInputRootElement"] { border: none !important; }
.st-key-askbar [data-testid="stTextInputRootElement"] { border: none !important; box-shadow: none !important; background: transparent !important; }
.st-key-askbar button { background: var(--sun) !important; color: var(--ink2) !important; }

/* ---------- live feed ---------- */
.fl-feed { background: #fff; border: var(--b); border-radius: 22px; padding: .55rem 1rem; overflow: hidden;
  white-space: nowrap; box-shadow: var(--shadow); display: flex; align-items: center; gap: .7rem; font-size: .9rem; }
.fl-feed .dot { width: 9px; height: 9px; border-radius: 50%; background: var(--coral); flex: none; animation: flBlink 1.4s infinite; }
.fl-feed .wrap { overflow: hidden; flex: 1; min-width: 0; }
.fl-feed .track { display: inline-flex; gap: 2.2rem; animation: flTicker 38s linear infinite; }
.fl-feed:hover .track { animation-play-state: paused; }
.fl-plus { color: var(--mint-dark); font-weight: 800; }

/* ---------- badges ---------- */
.fl-badge { display:inline-block; padding: 2px 11px; border-radius: 999px; font-size: .78rem; font-weight: 800; margin: 0 6px 6px 0;
  background: var(--paper-2); color: var(--muted); }
.fl-favor { background: var(--mint-soft); color: var(--mint-dark); }
.fl-session { background: var(--sun-soft); color: var(--sun-dark); }
.fl-cat { background: var(--sky-soft); color: #145A8D; }
.fl-urgent { background: var(--coral-soft); color: #B3321F; }
.fl-urgent::before { content: "● "; animation: flBlink 1.2s infinite; }

/* ---------- passport stamps ---------- */
.fl-passport { background: #fff; border: var(--b); border-radius: 22px; padding: 1.2rem; box-shadow: var(--shadow);
  background-image: repeating-linear-gradient(0deg, transparent 0 27px, #F4EFE4 27px 28px); }
.fl-stamps { display: flex; flex-wrap: wrap; gap: 1.1rem; justify-content: flex-start; }
.fl-stamp { --rot: -6deg; width: 112px; height: 112px; border-radius: 50%; border: 3px dashed; display: flex; flex-direction: column;
  align-items: center; justify-content: center; text-align: center; line-height: 1.15; font-size: .72rem; font-weight: 700;
  transform: rotate(var(--rot)); animation: flStamp .6s cubic-bezier(.2,.8,.3,1.2) both; background: rgba(255,255,255,.85); padding: 6px; }
.fl-stamp b { font-size: .86rem; font-weight: 900; display: block; margin-bottom: 2px; }
.fl-stamp.mint { border-color: var(--mint); color: var(--mint-dark); }
.fl-stamp.sun { border-color: #E0A800; color: var(--sun-dark); }
.fl-stamp.coral { border-color: var(--coral); color: #B3321F; }
.fl-stamp.empty { border-color: #D6CFBF; color: #9AA59F; }

/* ---------- ring & coin ---------- */
.fl-ring { animation: flRing 1.2s ease both; }
.fl-ringbox { display: flex; gap: 1rem; align-items: center; background: #fff; border: var(--b); border-radius: 18px;
  padding: .8rem 1rem; box-shadow: var(--shadow); }
.fl-ringbox .k { font-size: .85rem; line-height: 1.7; }
.fl-coin { position: fixed; left: 50%; bottom: 18%; z-index: 9999; font-size: 3rem; pointer-events: none;
  animation: flCoin 1.8s ease forwards; text-shadow: 0 6px 18px rgba(255,201,60,.6); }
.fl-coin small { display: block; font-size: 1rem; font-weight: 900; color: var(--mint-dark); text-align: center; }

/* ---------- sticker board hero ---------- */
.sb-hero { display: grid; grid-template-columns: minmax(0,1.15fr) minmax(0,.85fr); gap: 1.5rem; align-items: center; animation: flUp .5s ease both; }
.sb-eyebrow { color: var(--mint-dark); font-weight: 800; margin: 0 0 .3rem; font-size: 1.05rem; }
.sb-h1, .stMarkdown .sb-h1 { font-size: clamp(2.4rem, 4.6vw, 3.6rem) !important; font-weight: 900; line-height: 1.05; margin: 0; color: var(--ink2); letter-spacing: -.02em; }
.sb-h1 .hl { display: inline-block; background: var(--sun); border-radius: 14px; padding: 0 .25em; margin-top: .1em; }
.sb-lead, .stMarkdown .sb-lead { font-size: 1.15rem !important; color: #3D3D3D; margin: .6rem 0 0; max-width: 34rem; }
.sb-art { position: relative; max-width: 360px; margin: auto; }
.sb-art svg { width: 100%; display: block; animation: flFloat 5s ease-in-out infinite; }
.sb-sticker { position: absolute; background: #fff; border: var(--b); border-radius: 14px; box-shadow: var(--shadow-sm); padding: .3rem .8rem;
  font-weight: 800; font-size: .95rem; white-space: nowrap; animation: flPop .5s ease both; }
.sb-sticker.t1 { top: -4px; left: -14px; transform: rotate(-7deg); }
.sb-sticker.t2 { bottom: 26px; right: -18px; transform: rotate(6deg); background: var(--sky); animation-delay: .2s; }
.sb-steps { display: grid; grid-template-columns: repeat(3, minmax(0,1fr)); gap: 1rem; margin-top: 1rem; }
.sb-step { background: #fff; border: var(--b); border-radius: 20px; box-shadow: var(--shadow); padding: .9rem 1.1rem; animation: flUp .5s ease both;
  transition: transform .15s ease; }
.sb-step:hover { transform: translate(-2px,-2px) rotate(-.4deg); }
.sb-step .n { display: inline-flex; width: 34px; height: 34px; border-radius: 50%; border: var(--b); align-items: center; justify-content: center;
  font-weight: 900; margin-bottom: .4rem; }
.sb-step b { display: block; font-size: 1.15rem; font-weight: 900; }
.sb-step span { color: #3D3D3D; }
.sb-step:nth-child(2) { animation-delay: .08s; } .sb-step:nth-child(3) { animation-delay: .16s; }
@keyframes flFloat { 0%,100% { transform: translateY(0); } 50% { transform: translateY(-6px); } }

/* big action tiles (real buttons) */
.st-key-tile_favor button, .st-key-tile_learn button, .st-key-tile_join button, .st-key-tile_demo button {
  min-height: 150px !important; border-radius: 22px !important; box-shadow: var(--shadow) !important; text-align: left !important;
  justify-content: flex-start !important; align-items: flex-end !important; padding: 1.1rem 1.3rem !important; }
.st-key-tile_favor button, .st-key-tile_join button { background: var(--mint) !important; }
.st-key-tile_learn button, .st-key-tile_demo button { background: var(--sun) !important; }
.st-key-tile_favor button p, .st-key-tile_learn button p, .st-key-tile_join button p, .st-key-tile_demo button p {
  font-size: 1.55rem !important; font-weight: 900 !important; line-height: 1.12; white-space: normal !important;
  overflow: visible !important; text-overflow: clip !important; text-align: left !important; }
.st-key-tile_favor button > div, .st-key-tile_learn button > div, .st-key-tile_join button > div, .st-key-tile_demo button > div,
.st-key-tile_favor button span, .st-key-tile_learn button span, .st-key-tile_join button span, .st-key-tile_demo button span {
  justify-content: flex-start !important; width: 100%; white-space: normal !important; overflow: visible !important; }
.st-key-tile_favor button p, .st-key-tile_join button p { color: #0B3B2C !important; }
.st-key-tile_learn button p, .st-key-tile_demo button p { color: #4A3500 !important; }
.st-key-tile_favor button::before, .st-key-tile_learn button::before, .st-key-tile_join button::before, .st-key-tile_demo button::before {
  position: absolute; top: 1.1rem; left: 1.3rem; font-size: 1rem; font-weight: 700; }
.st-key-tile_favor button::before { content: "Help a neighbour"; color: #0B3B2C; }
.st-key-tile_learn button::before { content: "15 to 60 minutes"; color: #4A3500; }
.st-key-tile_join button::before { content: "New here? It's free"; color: #0B3B2C; }
.st-key-tile_demo button::before { content: "Just looking?"; color: #4A3500; }
.st-key-tile_favor button:hover, .st-key-tile_learn button:hover, .st-key-tile_join button:hover, .st-key-tile_demo button:hover {
  transform: translate(-3px,-3px) rotate(-1deg); box-shadow: 9px 9px 0 #1B1B1B !important; }
@media (max-width: 760px) { .sb-hero, .sb-steps { grid-template-columns: 1fr; } }

/* ---------- auth & helpers ---------- */
.fl-code { font-size: 2.1rem; letter-spacing: .55rem; font-weight: 900; text-align: center; padding: .8rem; background: var(--sun);
  border: var(--b); box-shadow: var(--shadow-sm); border-radius: 16px; color: var(--sun-dark); animation: flPop .4s ease both; }
.fl-rule { font-size: .86rem; margin: .1rem 0; font-weight: 600; }
.fl-ok { color: var(--mint-dark); } .fl-no { color: #A7B0AB; }
.fl-features { display: grid; grid-template-columns: 1fr 1fr; gap: .7rem; margin-top: 1rem; }
.fl-feature { background: #fff; border: var(--b); border-radius: 18px; padding: .8rem .95rem; box-shadow: var(--shadow);
  animation: flUp .5s ease both; transition: transform .2s ease; }
.fl-feature:hover { transform: translateY(-3px) rotate(-.5deg); }
.fl-feature b { display: block; font-weight: 900; }
.fl-feature span { color: var(--muted); font-size: .86rem; }
.fl-feature:nth-child(2) { animation-delay: .08s; } .fl-feature:nth-child(3) { animation-delay: .16s; } .fl-feature:nth-child(4) { animation-delay: .24s; }
.fl-muted { color: var(--muted); font-size: .9rem; }
.fl-sub { color: var(--muted); margin-top: -.7rem; margin-bottom: 1rem; font-weight: 600; }

@media (prefers-reduced-motion: reduce) { *, *::before { animation: none !important; transition: none !important; } }
@media (max-width: 640px) { .fl-features { grid-template-columns: 1fr; } }
</style>
"""


def apply():
    st.markdown(CSS, unsafe_allow_html=True)


def page_header(title, subtitle=""):
    st.title(title)
    if subtitle:
        st.markdown(f"<p class='fl-sub'>{subtitle}</p>", unsafe_allow_html=True)


def coin_pop(text="Paid!"):
    st.markdown(f"<div class='fl-coin'>🪙<small>{text}</small></div>", unsafe_allow_html=True)


def hands_art(sticker1="No money needed", sticker2="Verified", coin="+3"):
    """Original illustration: two hands passing a credit coin, with a heart."""
    return f"""
<div class="sb-art">
  <svg viewBox="0 0 320 300" role="img" aria-label="Two hands passing a credit coin">
    <circle cx="160" cy="150" r="130" fill="#E3F6EE" stroke="#1B1B1B" stroke-width="3"/>
    <path d="M18 205 C60 175 105 168 140 176 C152 179 160 188 156 196 C150 206 132 206 118 203" fill="#FFD9B8" stroke="#1B1B1B" stroke-width="3" stroke-linejoin="round"/>
    <path d="M302 205 C260 175 215 168 180 176 C168 179 160 188 164 196 C170 206 188 206 202 203" fill="#C98E62" stroke="#1B1B1B" stroke-width="3" stroke-linejoin="round"/>
    <circle cx="160" cy="160" r="36" fill="#FFC93C" stroke="#1B1B1B" stroke-width="3"/>
    <text x="160" y="172" text-anchor="middle" font-size="30" font-weight="800" fill="#1B1B1B" font-family="Nunito, sans-serif">{coin}</text>
    <path d="M160 108 C150 92 124 96 128 116 C131 130 160 144 160 144 C160 144 189 130 192 116 C196 96 170 92 160 108 Z"
          fill="#FF6B57" stroke="#1B1B1B" stroke-width="3" stroke-linejoin="round">
      <animateTransform attributeName="transform" type="scale" values="1;1.06;1" dur="1.6s" repeatCount="indefinite" additive="sum"/>
    </path>
  </svg>
  <div class="sb-sticker t1">{sticker1}</div>
  <div class="sb-sticker t2">{sticker2}</div>
</div>"""


def steps_html():
    return """
<div class="sb-steps">
  <div class="sb-step"><span class="n" style="background:#12B886;color:#fff">1</span><b>Post or find</b><span>A favor or a lesson</span></div>
  <div class="sb-step"><span class="n" style="background:#FFC93C">2</span><b>Meet and help</b><span>Credits held safely</span></div>
  <div class="sb-step"><span class="n" style="background:#FF6B57;color:#fff">3</span><b>Earn and repeat</b><span>Spend with anyone</span></div>
</div>"""


def live_strip(items):
    if not items:
        return ""
    track = "".join(f"<span>{f}</span>" for f in items * 2)
    return ("<div class='fl-feed'><span class='dot'></span><b>Live:</b><div class='wrap'><div class='track'>"
            f"{track}</div></div></div>")
