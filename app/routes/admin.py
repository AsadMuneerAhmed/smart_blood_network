from flask import Blueprint, render_template, redirect, url_for, flash, g, abort
from ..db import get_db
from ..services import analytics, forecasting, notifier, request_manager as rm
from ..utils.decorators import role_required, STAFF

bp = Blueprint("admin", __name__)


@bp.route("/dashboard")
@role_required(*STAFF)
def dashboard():
    db = get_db()
    return render_template("dashboard.html", s=analytics.stats(db), fc=forecasting.predict(db))


@bp.route("/admin")
@role_required("admin")
def panel():
    db = get_db()
    users = db.execute("SELECT * FROM users ORDER BY id DESC").fetchall()
    reports = db.execute("SELECT p.*, u.name rname, r.status rstatus FROM reports p JOIN users u ON u.id=p.reporter_id "
                         "JOIN requests r ON r.id=p.request_id ORDER BY p.status, p.id DESC").fetchall()
    return render_template("admin.html", users=users, reports=reports)


@bp.route("/admin/user/<int:uid>/toggle", methods=["POST"])
@role_required("admin")
def toggle(uid):
    if uid == g.user["id"]: abort(400)
    db = get_db()
    db.execute("UPDATE users SET active = 1 - active WHERE id=?", (uid,)); db.commit()
    return redirect(url_for("admin.panel"))


@bp.route("/admin/report/<int:pid>/<action>", methods=["POST"])
@role_required("admin")
def report_action(pid, action):
    db = get_db()
    p = db.execute("SELECT * FROM reports WHERE id=?", (pid,)).fetchone()
    if not p or action not in ("dismiss", "reject"): abort(404)
    if action == "reject": rm.set_closed(db, p["request_id"], "rejected")
    db.execute("UPDATE reports SET status=? WHERE id=?", ("actioned" if action == "reject" else "dismissed", pid)); db.commit()
    return redirect(url_for("admin.panel"))


@bp.route("/admin/tick", methods=["POST"])
@role_required("admin")
def tick():
    notifier.tick(get_db()); flash("Escalation and expiry jobs executed.", "ok")
    return redirect(url_for("admin.panel"))
