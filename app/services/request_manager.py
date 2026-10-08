"""Request lifecycle: create -> verify -> notify -> accept -> confirm -> fulfilled -> completed."""
import secrets
from config import Config as C
from . import ai_features as AI, notifier
from ..utils import validators as V
from ..utils.timeutil import now_s, parse, now, FMT

CLOSED = ("cancelled", "expired", "rejected", "completed")


def create(db, user, f):
    errs = V.validate_request(f)
    if errs: return None, errs[0]
    hosp = C.HOSPITALS[int(f["hospital"])]
    n24 = db.execute("SELECT COUNT(*) FROM requests WHERE requester_id=? AND created_at >= datetime('now','localtime','-1 day')",
                     (user["id"],)).fetchone()[0]
    if n24 >= C.MAX_REQUESTS_PER_DAY: return None, "Daily request limit reached. Contact a coordinator."
    desc, phone = V.clean(f["description"], 1000), V.clean(f["contact_phone"])
    dup = AI.find_duplicate(db, user["id"], f["blood_group"], hosp[0], desc, phone)
    if dup: return None, f"This looks like a duplicate of request #{dup}. Please use the existing request."
    rb = parse(f["required_before"]).strftime(FMT)
    pr = AI.final_priority(f["urgency"], AI.classify(desc, f["units"], rb))
    summary = AI.summarize(f["blood_group"], f["units"], hosp[0], rb, desc)
    cur = db.execute(
        "INSERT INTO requests(requester_id,patient_name,blood_group,units_required,hospital,city,lat,lng,required_before,"
        "urgency,priority,description,summary,contact_phone,radius_km,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (user["id"], V.clean(f["patient_name"], 80), f["blood_group"], int(f["units"]), hosp[0], hosp[1], hosp[2], hosp[3],
         rb, f["urgency"], pr, desc, summary, phone, C.START_RADIUS_KM, now_s()))
    for s in db.execute("SELECT id FROM users WHERE role IN ('coordinator','admin') AND active=1"):
        notifier.notify(db, s["id"], f"New {pr} request #{cur.lastrowid} awaiting verification.", cur.lastrowid)
    db.commit()
    return cur.lastrowid, None


def verify(db, rid, approve, hospital_ok=False):
    r = db.execute("SELECT * FROM requests WHERE id=?", (rid,)).fetchone()
    if not r or r["status"] != "pending_verification": return False
    if approve:
        db.execute("UPDATE requests SET verification_status='verified', status='active', hospital_verified=? WHERE id=?",
                   (int(hospital_ok), rid))
        notifier.notify(db, r["requester_id"], f"Request #{rid} verified. Matching donors now.", rid)
        db.commit()
        notifier.send_wave(db, rid)
    else:
        db.execute("UPDATE requests SET verification_status='rejected', status='rejected' WHERE id=?", (rid,))
        notifier.notify(db, r["requester_id"], f"Request #{rid} was rejected during verification.", rid)
        db.commit()
    return True


def respond(db, resp_id, donor_id, accept):
    s = db.execute("SELECT * FROM responses WHERE id=? AND donor_id=?", (resp_id, donor_id)).fetchone()
    if not s or s["response_status"] != "notified": return "This invitation is no longer open."
    r = db.execute("SELECT * FROM requests WHERE id=?", (s["request_id"],)).fetchone()
    if r["status"] not in notifier.OPEN: return "This request is closed."
    if not accept:
        db.execute("UPDATE responses SET response_status='declined', response_time=? WHERE id=?", (_secs(s), resp_id))
        db.commit(); return None
    if notifier.covered(db, r):
        notifier.close_pending(db, r["id"]); db.commit(); return "Enough donors have already accepted. Thank you!"
    db.execute("UPDATE responses SET response_status='accepted', response_time=?, confirm_token=? WHERE id=?",
               (_secs(s), secrets.token_urlsafe(6), resp_id))
    notifier.notify(db, r["requester_id"], f"A compatible donor accepted request #{r['id']}. Contact details are now visible.", r["id"])
    r = db.execute("SELECT * FROM requests WHERE id=?", (r["id"],)).fetchone()
    if notifier.covered(db, r):                # auto-stop remaining notifications
        notifier.close_pending(db, r["id"])
    db.commit(); return None


def _secs(s):
    return int((now() - parse(s["notified_at"])).total_seconds())


def confirm_donation(db, token):
    s = db.execute("SELECT * FROM responses WHERE confirm_token=?", (token.strip(),)).fetchone()
    if not s: return None, "Invalid confirmation code."
    if s["donation_confirmed"]: return None, "This donation was already confirmed."
    if s["response_status"] != "accepted": return None, "Donor has not accepted this request."
    t = now_s()
    db.execute("UPDATE responses SET donation_confirmed=1, confirmed_at=? WHERE id=?", (t, s["id"]))
    db.execute("UPDATE donors SET last_donation_date=?, total_donations=total_donations+1 WHERE user_id=?", (t[:10], s["donor_id"]))
    db.execute("UPDATE requests SET units_arranged=units_arranged+1 WHERE id=?", (s["request_id"],))
    r = db.execute("SELECT * FROM requests WHERE id=?", (s["request_id"],)).fetchone()
    if r["units_arranged"] >= r["units_required"]:
        db.execute("UPDATE requests SET status='fulfilled', fulfilled_at=? WHERE id=?", (t, r["id"]))
        notifier.close_pending(db, r["id"])
        notifier.notify(db, r["requester_id"], f"Request #{r['id']} is fulfilled. All units arranged.", r["id"])
    else:
        db.execute("UPDATE requests SET status='partially_fulfilled' WHERE id=?", (r["id"],))
    notifier.notify(db, s["donor_id"], "Thank you! Your donation was confirmed.", r["id"])
    db.commit()
    return r["id"], None


def set_closed(db, rid, status):
    db.execute("UPDATE requests SET status=? WHERE id=?", (status, rid))
    notifier.close_pending(db, rid)
    db.commit()
