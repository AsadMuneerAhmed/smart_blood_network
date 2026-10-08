"""Smart Donor Matcher: compatibility -> eligibility -> distance -> score -> rank.
score = 35% distance + 20% availability + 15% last-donation gap + 15% past response behaviour + 15% urgency fit"""
from config import Config as C
from .compatibility import donors_for
from .eligibility import check
from .geo import haversine
from ..utils.timeutil import parse, now

DIST_NORM_KM = 20.0
URGENCY_WEIGHT = {"critical": 1.0, "urgent": 0.6, "normal": 0.3}


def _score(dist, d, hist, priority):
    ds = max(0.0, 1 - dist / DIST_NORM_KM)
    av = 1.0 if d["available"] else 0.0
    last = parse(d["last_donation_date"]) if d["last_donation_date"] else None
    gap = 1.0 if not last else min(1.0, (now() - last).days / (C.GAP_DAYS * 2))
    a, dn = hist.get(d["user_id"], (0, 0))
    beh = (a + 0.7 * 2) / (a + dn + 2)            # smoothed accept rate
    fit = 1 - URGENCY_WEIGHT.get(priority, 0.3) * min(dist / DIST_NORM_KM, 1)
    return round(100 * (0.35 * ds + 0.20 * av + 0.15 * gap + 0.15 * beh + 0.15 * fit), 1)


def rank(db, req, radius=None, exclude=(), include_ineligible=False):
    radius = radius or req["radius_km"] or C.START_RADIUS_KM
    groups = donors_for(req["blood_group"])
    ph = ",".join("?" * len(groups))
    rows = db.execute(
        f"SELECT d.*, u.name, u.active FROM donors d JOIN users u ON u.id=d.user_id "
        f"WHERE d.blood_group IN ({ph}) AND d.user_id != ?", (*groups, req["requester_id"])).fetchall()
    hist = {r["donor_id"]: (r["a"], r["d"]) for r in db.execute(
        "SELECT donor_id, SUM(response_status='accepted') a, SUM(response_status='declined') d "
        "FROM responses GROUP BY donor_id")}
    out = []
    for d in rows:
        if d["user_id"] in exclude: continue
        dist = haversine(req["lat"], req["lng"], d["lat"], d["lng"])
        if dist > radius: continue
        ok, why = check(d)
        if not ok and not include_ineligible: continue
        out.append(dict(donor_id=d["user_id"], name=d["name"], area=d["area"], blood_group=d["blood_group"],
                        distance=round(dist, 1), eligible=ok, reason=why,
                        score=_score(dist, d, hist, req["priority"]) if ok else None))
    out.sort(key=lambda m: (not m["eligible"], -(m["score"] or 0), m["distance"]))
    return out
