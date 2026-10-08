from datetime import timedelta
from config import Config as C
from ..utils.timeutil import parse, now


def check(d):
    """d: donor row joined with users.active. Returns (eligible, reason)."""
    if not d["active"]: return False, "Account disabled"
    if not C.MIN_AGE <= d["age"] <= C.MAX_AGE: return False, "Age out of range"
    if not d["available"]: return False, "Marked unavailable"
    u = parse(d["unavailable_until"]) if d["unavailable_until"] else None
    if u and u > now(): return False, f"Unavailable until {u:%d %b}"
    last = parse(d["last_donation_date"]) if d["last_donation_date"] else None
    if last and now() - last < timedelta(days=C.GAP_DAYS):
        return False, f"Donated {(now() - last).days} days ago (min {C.GAP_DAYS})"
    return True, "Eligible"
