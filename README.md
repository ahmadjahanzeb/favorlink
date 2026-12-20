# 🔗 FavorLink — swap favors and knowledge, no money needed

One network, one credit wallet, two kinds of help:
- 🤝 **Favors** — everyday tasks (move a sofa, fix a laptop, pick up medicine), priced 1–5 credits by effort.
- 🎓 **Learning sessions** — 15–60 minute knowledge sessions, priced by length (15 min = 1 credit … 60 min = 4).

Credits earned by doing favors **or** teaching can be spent on **any** favor or lesson from **anyone**.

## What makes it different
1. **Verified learning sessions.** When a teacher accepts, the app generates a secret 4-digit code shown only to the teacher.
   The learner can only complete the session by entering that code **and** writing what they learned.
   Each verified session goes into their **Learning Passport**.
2. **Reputation credits & trust levels.** Every completed favor or session raises your level:
   🌱 Newcomer → 🤝 Helper → ⭐ Trusted Neighbour → 🏆 Community Hero, with a city **Heroes** leaderboard.
3. **Safe escrow.** Credits are held when a request is accepted and paid only after both people confirm. Cancel = refund.
   Every credit movement is in a ledger, and the wallet checks that balance = ledger.

## Design: "Sticker board"
Mint for favors, sunshine for learning, coral for urgent, sky for verified. Ink-outlined sticker cards with solid shadows,
an original hands-and-coin illustration, big action tiles, a live activity strip, ticket cards with tear-off credit stubs,
a Learning Passport with ink stamps, a give-and-receive ring, a community constellation map and a coin pop when credits move.

## Interactive touches
- ⚡ One-click demo login buttons on the welcome page
- 🔎 Live smart search with tap-to-try examples and quick filters (no submit button needed)
- 👀 Live preview card while you write a post
- 🚀 Quick-start checklist with progress, and a 🔔 sidebar alert for anything waiting on you
- 🎈 Celebration when an exchange completes, and a 📈 credit balance chart in the wallet
- Stays logged in when you refresh the page

## Try it (one-click demo buttons, or password `Demo@1234`)
- `ahmed@demo.com` wants to learn Python · `ali@demo.com` teaches Python and needs help moving · `hamza@demo.com` helps with lifting

**Demo 1, learning session:** Ahmed → Find Help → tap "learn coding" → Book → Ali → My Exchanges → Accept →
Mark session delivered (code appears) → Ahmed → My Exchanges → enter code + what he learned → Learning Passport.

**Demo 2, favor:** Hamza (0 credits) → Find Help → Browse & filter → Requests → "Need help moving a sofa" → Help →
Ali accepts → both mark done → Hamza earns 3 credits and moves up a trust level.

Smart matching works offline (no paid API) and understands English + Roman Urdu (e.g. "dawai pickup", "roti banana").

## Security
- **Sign-up rules:** valid name, real email (disposable domains blocked), and a password with at least 8 characters,
  an uppercase letter, a lowercase letter and a symbol. A live checklist and friendly alerts under each field explain how to fix mistakes.
- **Email verification:** 6-digit one-time code, stored only as a hash, expires in 10 min, max 5 tries,
  60 s resend cooldown and max 5 codes per hour. Unverified accounts cannot log in.
- **Login protection:** 5 wrong passwords lock the account for 15 min; error messages never reveal
  whether an email is registered; equal-time checks for unknown emails.
- **Sessions:** signed, expiring tokens (HMAC-SHA256) keep you logged in on refresh; auto log-out after 30 min idle.
- **Passwords** hashed with salted scrypt (werkzeug). Change password and reset-by-email included.
- **Input & output safety:** all text is cleaned and length-limited before saving, and escaped before display
  (no link/HTML/markdown injection). All SQL uses parameters (no SQL injection).
- **Security activity log** for every account (log-ins, failed attempts, locks, resets).
- **Human check** (a quick sum) after 3 wrong log-in attempts, to slow down bots.
- **Security alert emails** when a password is changed or reset, or an account gets locked.
- **Anti-spam:** max 10 pending requests per user, max 30 new accounts per hour app-wide.

Email works for free with a Gmail App Password (see `secrets_example.toml`). Without it, the app runs in
demo mode and shows codes on screen.

## Safety rules enforced
No self-exchanges · no overspending · no double accept · no double payment · wrong session code rejected ·
only owners edit their posts · one review per exchange · passwords hashed.

## Run locally
```
pip install -r requirements.txt
streamlit run app.py
```
Tech: Python, Streamlit, SQLite. Hosted free on Streamlit Community Cloud.
