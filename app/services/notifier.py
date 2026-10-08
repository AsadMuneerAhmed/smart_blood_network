"""Notification service + escalation waves: top 5 -> wait -> next 10 -> expand radius."""
import logging
from config import Config as C
from . import matcher
from .privacy import approx_label
from ..utils.timeutil import now_s, ago

log = logging.getLogger("notify")
OPEN = ("active", "donors_contacted", "partially_fulfilled")


def notify(db, user_id, message, request_id=None, channel="in-app"):
    try:
        db.execute("INSERT INTO notifications(user_id,request_id,message,channel,created_at) VALUES(?,?,?,?,?)",
                   (user_id, request_id, message, channel, now_s()))
        log.info("[%s -> user %s] %s", channel, user_id, message.replace("\n", " | "))  # email/SMS simulated
    except Exception:
        log.exception("notification failed")  # a failed notification must never break the flow


def covered(db, req):
    pending = db.execute("SELECT COUNT(*) FROM responses WHERE request_id=? AND response_status='accepted' "
                         "AND donation_confirmed=0", (req["id"],)).fetchone()[0]
    return req["units_arranged"] + pending >= req["units_required"]


def close_pending(db, rid):
    db.execute("UPDATE responses SET response_status='closed' WHERE request_id=? AND response_status='notified'", (rid,))


def send_wave(db, rid):
    req = db.execute("SELECT * FROM requests WHERE id=?", (rid,)).fetchone()
    if not req or req["status"] not in OPEN or req["verification_status"] != "verified":
        return 0
    if covered(db, req):                       # enough donors accepted -> stop automatically
        close_pending(db, rid); db.commit(); return 0
    seen = {r[0] for r in db.execute("SELECT donor_id FROM responses WHERE request_id=?", (rid,))}
    radius, ranked, expanded = req["radius_km"], [], False
    while True:
        ranked = matcher.rank(db, req, radius=radius, exclude=seen)
        if ranked or radius >= C.MAX_RADIUS_KM: break
        radius = min(radius + C.RADIUS_STEP_KM, C.MAX_RADIUS_KM); expanded = True
    batch = ranked[:C.WAVE_FIRST if req["wave"] == 0 else C.WAVE_NEXT]
    t = now_s()
    for m in batch:
        db.execute("INSERT INTO responses(request_id,donor_id,match_score,distance_km,notified_at,wave) VALUES(?,?,?,?,?,?)",
                   (rid, m["donor_id"], m["score"], m["distance"], t, req["wave"] + 1))
        notify(db, m["donor_id"], f"URGENT {req['blood_group']} BLOOD REQUIRED\n{req['hospital']}\n"
               f"Approximately {m['distance']:.1f} km away\n{req['units_required']} unit(s) required\n"
               f"Required by {req['required_before'][:16]}", rid)
        notify(db, m["donor_id"], f"Blood request #{rid} near you ({req['blood_group']})", rid, "sms")
    if expanded:
        notify(db, req["requester_id"], f"Search radius expanded to {radius:g} km for request #{rid}.", rid)
    status = "donors_contacted" if (batch and req["status"] == "active") else req["status"]
    db.execute("UPDATE requests SET radius_km=?, wave=wave+1, last_wave_at=?, status=? WHERE id=?",
               (radius, t, status, rid))
    if batch:
        notify(db, req["requester_id"], f"Wave {req['wave'] + 1}: {len(batch)} compatible donors notified. "
               + approx_label(batch[0]["distance"]), rid)
    db.commit()
    return len(batch)


def tick(db):
    """Scheduler job: expire old requests, then escalate waits that timed out."""
    for r in db.execute("SELECT id, requester_id FROM requests WHERE required_before < ? AND status IN "
                        "('pending_verification','active','donors_contacted','partially_fulfilled')", (now_s(),)).fetchall():
        db.execute("UPDATE requests SET status='expired' WHERE id=?", (r["id"],))
        close_pending(db, r["id"])
        notify(db, r["requester_id"], f"Request #{r['id']} expired.", r["id"])
    db.commit()
    for r in db.execute("SELECT id FROM requests WHERE verification_status='verified' AND status IN "
                        "('active','donors_contacted','partially_fulfilled') AND (last_wave_at IS NULL OR last_wave_at <= ?)",
                        (ago(seconds=C.WAVE_WAIT_SECONDS),)).fetchall():
        send_wave(db, r["id"])
