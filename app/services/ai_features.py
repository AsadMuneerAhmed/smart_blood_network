"""Offline, rule-based AI features (no API key needed)."""
import re
from difflib import SequenceMatcher
from config import Config as C
from ..utils.timeutil import parse, now, ago

CRIT = ("accident", "surgery", "operation", "bleeding", "emergency", "icu", "trauma", "delivery", "critical", "ot ")
URG = ("urgent", "asap", "immediately", "today", "quickly", "dengue", "thalassemia")
RANK = {"normal": 0, "urgent": 1, "critical": 2}


def classify(description, units, required_before):
    """Priority classification: Normal / Urgent / Critical."""
    text = (description or "").lower()
    rb = parse(required_before)
    hrs = (rb - now()).total_seconds() / 3600 if rb else 99
    pts = 3 if hrs <= 3 else 2 if hrs <= 12 else 1 if hrs <= 24 else 0
    pts += 2 * any(k in text for k in CRIT) + 1 * any(k in text for k in URG) + (1 if int(units) >= 4 else 0)
    return "critical" if pts >= 4 else "urgent" if pts >= 2 else "normal"


def final_priority(chosen, ai):
    return max(chosen, ai, key=lambda p: RANK[p])


def summarize(bg, units, hospital, required_before, description):
    """Donor-friendly one-liner from a long description."""
    text = (description or "").lower()
    why = next((k.strip() for k in CRIT + URG if k in text), None)
    rb = parse(required_before)
    when = "today" if rb and rb.date() == now().date() else (rb.strftime("%d %b") if rb else "soon")
    s = f"{bg} blood needed at {hospital}: {units} unit(s), by {rb.strftime('%I:%M %p') if rb else ''} {when}".replace("  ", " ")
    return s + (f" ({why} case)" if why else "") + "."


def _norm(t):
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", "", (t or "").lower())).strip()


def find_duplicate(db, requester_id, bg, hospital, description, phone):
    """Same group+hospital by same requester/phone within 24h, or very similar text at same hospital."""
    rows = db.execute(
        "SELECT * FROM requests WHERE created_at >= ? AND hospital=? AND blood_group=? "
        "AND status NOT IN ('cancelled','rejected','expired')", (ago(hours=C.DUP_WINDOW_HOURS), hospital, bg)).fetchall()
    for r in rows:
        if r["requester_id"] == requester_id or r["contact_phone"] == phone:
            return r["id"]
        if SequenceMatcher(None, _norm(r["description"]), _norm(description)).ratio() >= C.DUP_SIMILARITY:
            return r["id"]
    return None
