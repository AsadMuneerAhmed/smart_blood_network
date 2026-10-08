from flask import Blueprint, render_template, request, redirect, url_for, flash, g, abort
from config import Config as C
from ..db import get_db
from ..services import request_manager as rm, matcher
from ..utils.decorators import login_required, role_required, STAFF
from ..utils.timeutil import now_s

bp = Blueprint("req", __name__)


@bp.route("/requests/new", methods=["GET", "POST"])
@role_required("requester")
def new():
    if request.method == "POST":
        rid, err = rm.create(get_db(), g.user, request.form)
        if not err:
            flash("Request submitted. A coordinator will verify it shortly.", "ok")
            return redirect(url_for("req.detail", rid=rid))
        flash(err, "error")
    return render_template("request_new.html", C=C, f=request.form)


@bp.route("/requests")
@login_required
def my_requests():
    if g.user["role"] == "donor": abort(403)
    f, where, args = request.args, [], []
    if g.user["role"] == "requester":
        where.append("requester_id=?"); args.append(g.user["id"])
    for col, key in (("blood_group", "blood_group"), ("city", "city"), ("hospital", "hospital"), ("status", "status"),
                     ("priority", "urgency"), ("verification_status", "verification")):
        if f.get(key): where.append(f"{col}=?"); args.append(f[key])
    if f.get("date"): where.append("date(created_at)=?"); args.append(f["date"])
    rows = get_db().execute("SELECT * FROM requests" + (" WHERE " + " AND ".join(where) if where else "") +
                            " ORDER BY id DESC LIMIT 200", args).fetchall()
    return render_template("requests.html", rows=rows, f=f, C=C)


def _can_view(db, r):
    u = g.user
    if u["role"] in STAFF or r["requester_id"] == u["id"]: return True
    return u["role"] == "donor" and db.execute("SELECT 1 FROM responses WHERE request_id=? AND donor_id=?", (r["id"], u["id"])).fetchone()


@bp.route("/requests/<int:rid>")
@login_required
def detail(rid):
    db = get_db()
    r = db.execute("SELECT * FROM requests WHERE id=?", (rid,)).fetchone()
    if not r: abort(404)
    if not _can_view(db, r): abort(403)
    staff, owner = g.user["role"] in STAFF, r["requester_id"] == g.user["id"]
    resp = preview = []
    if staff or owner:
        resp = db.execute("SELECT s.*, d.area, u.name, u.phone, u.email FROM responses s JOIN donors d ON d.user_id=s.donor_id "
                          "JOIN users u ON u.id=s.donor_id WHERE s.request_id=? ORDER BY s.match_score DESC", (rid,)).fetchall()
    if staff and r["status"] in ("pending_verification", "active", "donors_contacted", "partially_fulfilled"):
        allm = matcher.rank(db, r, radius=max(r["radius_km"], C.START_RADIUS_KM), include_ineligible=True)
        preview = [m for m in allm if m["eligible"]][:8] + [m for m in allm if not m["eligible"]][:3]
    reporter = db.execute("SELECT 1 FROM reports WHERE request_id=? AND reporter_id=?", (rid, g.user["id"])).fetchone()
    return render_template("request_detail.html", r=r, resp=resp, preview=preview, staff=staff, owner=owner, reported=bool(reporter))


@bp.route("/requests/<int:rid>/cancel", methods=["POST"])
@login_required
def cancel(rid):
    db = get_db()
    r = db.execute("SELECT * FROM requests WHERE id=?", (rid,)).fetchone()
    if not r or (r["requester_id"] != g.user["id"] and g.user["role"] not in STAFF): abort(403)
    if r["status"] not in rm.CLOSED:
        rm.set_closed(db, rid, "cancelled"); flash("Request cancelled.", "ok")
    return redirect(url_for("req.detail", rid=rid))


@bp.route("/requests/<int:rid>/complete", methods=["POST"])
@login_required
def complete(rid):
    db = get_db()
    r = db.execute("SELECT * FROM requests WHERE id=?", (rid,)).fetchone()
    if not r or (r["requester_id"] != g.user["id"] and g.user["role"] not in STAFF): abort(403)
    if r["status"] == "fulfilled":
        rm.set_closed(db, rid, "completed"); flash("Request marked as completed.", "ok")
    else:
        flash("Only fulfilled requests can be completed.", "error")
    return redirect(url_for("req.detail", rid=rid))


@bp.route("/requests/<int:rid>/report", methods=["POST"])
@login_required
def report(rid):
    db = get_db()
    reason = (request.form.get("reason") or "").strip()[:300]
    if len(reason) < 5:
        flash("Describe why this request looks suspicious.", "error")
    elif not db.execute("SELECT 1 FROM reports WHERE request_id=? AND reporter_id=?", (rid, g.user["id"])).fetchone():
        db.execute("INSERT INTO reports(request_id,reporter_id,reason,created_at) VALUES(?,?,?,?)", (rid, g.user["id"], reason, now_s()))
        db.commit(); flash("Report sent to the administrators.", "ok")
    return redirect(url_for("req.detail", rid=rid))
