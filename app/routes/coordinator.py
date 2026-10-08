from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from config import Config as C
from ..db import get_db
from ..services import request_manager as rm, notifier
from ..services.eligibility import check
from ..utils.decorators import role_required, STAFF

bp = Blueprint("coord", __name__, url_prefix="/coordinator")


@bp.route("/", strict_slashes=False)
@role_required(*STAFF)
def home():
    db = get_db()
    pending = db.execute("SELECT * FROM requests WHERE status='pending_verification' ORDER BY id").fetchall()
    live = db.execute("SELECT * FROM requests WHERE status IN ('active','donors_contacted','partially_fulfilled') ORDER BY id DESC").fetchall()
    return render_template("coordinator.html", pending=pending, live=live)


@bp.route("/verify/<int:rid>", methods=["POST"])
@role_required(*STAFF)
def verify(rid):
    approve = request.form.get("action") == "approve"
    if rm.verify(get_db(), rid, approve, bool(request.form.get("hospital_ok"))):
        flash(f"Request #{rid} {'verified and donors notified' if approve else 'rejected'}.", "ok")
    return redirect(url_for("coord.home"))


@bp.route("/escalate/<int:rid>", methods=["POST"])
@role_required(*STAFF)
def escalate(rid):
    n = notifier.send_wave(get_db(), rid)
    flash(f"{n} more donor(s) notified." if n else "No further donors to notify (or request already covered).", "ok")
    return redirect(url_for("req.detail", rid=rid))


@bp.route("/confirm", methods=["POST"])
@role_required(*STAFF)
def confirm_code():
    return redirect(url_for("coord.confirm", token=request.form.get("token", "").strip() or "x"))


@bp.route("/confirm/<token>", methods=["GET", "POST"])
@role_required(*STAFF)
def confirm(token):
    db = get_db()
    s = db.execute("SELECT s.*, r.hospital, r.blood_group, r.units_required, r.units_arranged, u.name FROM responses s "
                   "JOIN requests r ON r.id=s.request_id JOIN users u ON u.id=s.donor_id WHERE s.confirm_token=?", (token,)).fetchone()
    if not s:
        flash("Invalid confirmation code.", "error"); return redirect(url_for("coord.home"))
    if request.method == "POST":
        rid, err = rm.confirm_donation(db, token)
        flash(err or "Donation confirmed. Units updated.", "error" if err else "ok")
        return redirect(url_for("req.detail", rid=s["request_id"]))
    return render_template("confirm.html", s=s)


@bp.route("/donors")
@role_required(*STAFF)
def donors():
    from flask import g
    f, where, args = request.args, [], []
    if f.get("blood_group"): where.append("d.blood_group=?"); args.append(f["blood_group"])
    if f.get("city"): where.append("d.city=?"); args.append(f["city"])
    if f.get("available") in ("0", "1"): where.append("d.available=?"); args.append(int(f["available"]))
    if f.get("last_before"): where.append("(d.last_donation_date IS NULL OR d.last_donation_date<=?)"); args.append(f["last_before"])
    rows = db_rows = get_db().execute("SELECT d.*, u.name, u.phone, u.active FROM donors d JOIN users u ON u.id=d.user_id" +
                                      (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY d.user_id DESC LIMIT 300", args).fetchall()
    out = []
    for d in rows:
        ok, why = check(d)
        if f.get("eligible") in ("0", "1") and ok != (f["eligible"] == "1"): continue
        out.append((d, ok, why))
    return render_template("donors.html", rows=out, f=f, C=C, is_admin=g.user["role"] == "admin")
