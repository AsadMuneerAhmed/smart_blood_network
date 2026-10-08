import io
from flask import Blueprint, render_template, request, redirect, url_for, flash, g, abort, Response
from config import Config as C
from ..db import get_db
from ..services import request_manager as rm
from ..services.eligibility import check
from ..utils.decorators import role_required
from ..utils import validators as V

bp = Blueprint("donor", __name__, url_prefix="/donor")


@bp.route("/", strict_slashes=False)
@role_required("donor")
def home():
    db = get_db()
    d = db.execute("SELECT d.*, u.active FROM donors d JOIN users u ON u.id=d.user_id WHERE user_id=?", (g.user["id"],)).fetchone()
    q = ("SELECT s.*, r.blood_group, r.hospital, r.units_required, r.priority, r.summary, r.required_before, r.status, r.requester_id "
         "FROM responses s JOIN requests r ON r.id=s.request_id WHERE s.donor_id=? ")
    invites = db.execute(q + "AND s.response_status='notified' AND r.status IN ('active','donors_contacted','partially_fulfilled') ORDER BY s.id DESC", (g.user["id"],)).fetchall()
    history = db.execute(q + "AND s.response_status!='notified' ORDER BY s.id DESC LIMIT 20", (g.user["id"],)).fetchall()
    return render_template("donor_home.html", d=d, ok=check(d), invites=invites, history=history, C=C)


@bp.route("/profile", methods=["POST"])
@role_required("donor")
def profile():
    f = request.form
    try:
        age = int(f.get("age", ""))
        assert C.MIN_AGE <= age <= C.MAX_AGE and f.get("area") in C.LOCATIONS
    except (ValueError, AssertionError):
        flash("Check your age and area.", "error"); return redirect(url_for("donor.home"))
    city, lat, lng = C.LOCATIONS[f["area"]]
    db = get_db()
    old = db.execute("SELECT area, lat, lng FROM donors WHERE user_id=?", (g.user["id"],)).fetchone()
    if old["area"] != f["area"]:
        import random
        lat, lng = lat + random.uniform(-.015, .015), lng + random.uniform(-.015, .015)
    else:
        lat, lng = old["lat"], old["lng"]
    db.execute("UPDATE donors SET age=?, area=?, city=?, lat=?, lng=?, address=?, available=?, unavailable_until=? WHERE user_id=?",
               (age, f["area"], city, lat, lng, V.clean(f.get("address"), 200), 1 if f.get("available") else 0,
                f.get("unavailable_until") or None, g.user["id"]))
    db.commit(); flash("Profile updated.", "ok")
    return redirect(url_for("donor.home"))


@bp.route("/respond/<int:sid>", methods=["POST"])
@role_required("donor")
def respond(sid):
    accept = request.form.get("action") == "accept"
    err = rm.respond(get_db(), sid, g.user["id"], accept)
    flash(err or ("Thank you! Show your QR code at the hospital." if accept else "Response recorded."), "error" if err else "ok")
    return redirect(url_for("donor.qr", sid=sid) if accept and not err else url_for("donor.home"))


@bp.route("/qr/<int:sid>")
@role_required("donor")
def qr(sid):
    s = get_db().execute("SELECT s.*, r.hospital, r.blood_group FROM responses s JOIN requests r ON r.id=s.request_id "
                         "WHERE s.id=? AND s.donor_id=? AND s.response_status='accepted'", (sid, g.user["id"])).fetchone()
    if not s: abort(404)
    return render_template("qr.html", s=s, url=request.host_url + "coordinator/confirm/" + s["confirm_token"])


@bp.route("/qr/<int:sid>.svg")
@role_required("donor")
def qr_svg(sid):
    s = get_db().execute("SELECT confirm_token FROM responses WHERE id=? AND donor_id=?", (sid, g.user["id"])).fetchone()
    if not s: abort(404)
    try:
        import qrcode, qrcode.image.svg
        buf = io.BytesIO()
        qrcode.make(request.host_url + "coordinator/confirm/" + s["confirm_token"],
                    image_factory=qrcode.image.svg.SvgPathImage).save(buf)
        return Response(buf.getvalue(), mimetype="image/svg+xml")
    except ImportError:
        abort(404)
