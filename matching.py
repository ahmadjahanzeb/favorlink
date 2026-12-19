"""FavorLink hybrid matching: manual filters + transparent smart scoring (works offline, no API needed)."""
import re

from listings import get_active_listings, get_owner_skills

# Small built-in "understanding" layer: maps everyday words (English + Roman Urdu)
# to the skill words providers use. Extend this freely.
SYNONYMS = {
    "coding": ["programming", "python", "code"],
    "programming": ["coding", "python", "code"],
    "code": ["coding", "programming", "python"],
    "tuition": ["homework", "tutoring", "basics"],
    "maths": ["math", "mathematics"],
    "excel": ["spreadsheet", "formulas", "budget"],
    "spreadsheet": ["excel", "budget"],
    "english": ["spoken", "interview", "language"],
    "angrezi": ["english", "spoken"],
    "interview": ["english", "cv", "job"],
    "cv": ["resume", "job", "career"],
    "resume": ["cv", "job"],
    "design": ["canva", "poster", "logo"],
    "logo": ["design", "canva", "poster"],
    "poster": ["design", "canva"],
    "roti": ["chapati", "cooking"],
    "move": ["moving", "furniture", "shifting", "lifting"],
    "moving": ["move", "furniture", "shifting", "lifting"],
    "shift": ["moving", "furniture", "shifting"],
    "shifting": ["moving", "furniture", "move"],
    "sofa": ["furniture", "moving", "lifting"],
    "bed": ["furniture", "moving"],
    "furniture": ["moving", "sofa", "lifting"],
    "heavy": ["lifting", "moving", "furniture"],
    "laptop": ["computer", "pc", "windows", "slow", "tech"],
    "computer": ["laptop", "pc", "windows", "tech"],
    "pc": ["laptop", "computer", "windows"],
    "slow": ["laptop", "computer", "virus"],
    "virus": ["laptop", "windows", "slow"],
    "phone": ["mobile", "tech", "setup"],
    "mobile": ["phone", "tech"],
    "medicine": ["pharmacy", "pickup", "errand"],
    "dawai": ["medicine", "pharmacy", "pickup"],
    "grocery": ["shopping", "errand", "pickup"],
    "sauda": ["grocery", "shopping", "errand"],
    "pickup": ["drop", "ride", "errand"],
    "ride": ["drop", "pickup", "bike"],
    "drop": ["ride", "pickup"],
    "cook": ["cooking", "meal", "food", "biryani"],
    "cooking": ["cook", "meal", "food"],
    "khana": ["cooking", "meal", "food"],
    "food": ["cooking", "meal"],
    "fan": ["fans", "fitting", "electrical", "switch"],
    "bijli": ["electrical", "wiring", "fan", "switch"],
    "electrician": ["electrical", "fan", "switch", "wiring"],
    "homework": ["tutoring", "maths", "english", "kids"],
    "padhai": ["homework", "tutoring"],
    "tuition": ["homework", "tutoring"],
    "kids": ["homework", "children"],
}

STOPWORDS = {"i", "a", "an", "the", "to", "for", "and", "of", "in", "on", "me", "my", "need",
             "want", "help", "with", "learn", "learning", "teach", "know", "get", "make", "fix", "someone", "who", "can", "how", "is", "please", "some"}


def words(text):
    return set(re.findall(r"[a-z0-9]+", (text or "").lower()))


def expand_query(text):
    """Return (core words, expanded words) for a free-text request."""
    core = words(text) - STOPWORDS
    expanded = set(core)
    for w in core:
        expanded.update(SYNONYMS.get(w, []))
        if w.endswith("s"):
            expanded.add(w[:-1])
    return core, expanded


def score_listing(item, owner_skills, query_core, query_expanded, category, user_location, user_credits):
    """Score one listing out of 100 and explain why."""
    score, reasons = 0, []
    skill_words = set()
    for s in owner_skills:
        skill_words |= words(s)
    title_words = words(item["title"])

    # +40 exact skill match in the listing title; +30 related word; +15 provider lists the skill
    if query_core & title_words:
        score += 40
        reasons.append(f"Skill match: {', '.join(sorted(query_core & title_words))}")
    elif query_expanded & title_words:
        score += 30
        reasons.append(f"Related skill: {', '.join(sorted(query_expanded & title_words))}")
    elif query_expanded & skill_words:
        score += 15
        reasons.append(f"Provider also knows: {', '.join(sorted(query_expanded & skill_words))}")

    # +25 same category
    if category and item["category"] == category:
        score += 25
        reasons.append(f"Same category ({category})")

    # +20 keywords in description
    desc_hits = query_expanded & words(item["description"])
    if desc_hits:
        score += 20
        reasons.append(f"Description mentions: {', '.join(sorted(desc_hits)[:4])}")

    # +10 same location
    if user_location and item["owner_location"] and user_location.strip().lower() == item["owner_location"].strip().lower():
        score += 10
        reasons.append(f"Same city ({item['owner_location']})")

    # +5 within budget
    if user_credits is not None and item["credit_cost"] <= user_credits:
        score += 5
        reasons.append("Within your credit budget")

    return min(score, 100), reasons


def smart_matches(user, search_text, category=None, listing_type="offer", limit=10, kind=None):
    """Ranked recommendations for the logged-in user."""
    listings = get_active_listings(listing_type, exclude_user_id=user["id"], kind=kind)
    skills = get_owner_skills({l["user_id"] for l in listings})
    core, expanded = expand_query(search_text)
    results = []
    for item in listings:
        s, reasons = score_listing(item, skills.get(item["user_id"], []), core, expanded,
                                   category, user.get("location"), user.get("credits"))
        # Require some relevance to the query or category, otherwise it's just noise
        if (core and s >= 35) or (not core and category and item["category"] == category):
            results.append({**item, "score": s, "reasons": reasons})
    results.sort(key=lambda r: (-r["score"], r["credit_cost"]))
    return results[:limit]


def manual_search(user_id, keyword="", category=None, location="", max_cost=5, listing_type="offer", kind=None):
    """Plain filter search: keyword, category, location and credit cost."""
    listings = get_active_listings(listing_type, exclude_user_id=user_id, kind=kind)
    skills = get_owner_skills({l["user_id"] for l in listings})
    kw = keyword.strip().lower()
    out = []
    for item in listings:
        haystack = " ".join([item["title"], item["description"] or "", " ".join(skills.get(item["user_id"], []))]).lower()
        if kw and kw not in haystack:
            continue
        if category and item["category"] != category:
            continue
        if location and (item["owner_location"] or "").strip().lower() != location.strip().lower():
            continue
        if item["credit_cost"] > max_cost:
            continue
        out.append(item)
    return out
