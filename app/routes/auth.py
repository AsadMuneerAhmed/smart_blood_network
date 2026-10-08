import time
from flask import Blueprint, render_template, request, redirect, url_for, flash, session, g
from werkzeug.security import generate_password_hash, check_password_hash
from config import Config as C
from ..db import get_db
from ..utils import validators as V
from ..utils.timeutil import now_s

bp = Blueprint("auth", __name__)
_attempts = {}
HOME = {"requester": "req.my_requests", "donor": "donor.home", "coordinator": "coord.home", "admin": "admin.dashboard"}


@bp.route("/")
def index():
    return redirect(url_for(HOME[g.user["role"]]) if g.user else url_for("auth.login"))


@bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        f = request.form
        errs = V.validate_registration(f)
        db = get_db()
        if not errs and db.execute("SELECT 1 FROM users WHERE email=?", (f["email"].strip().lower(),)).fetchone():
            errs.append("An account with this email already exists.")
        if errs:
            for e in errs: flash(e, "error")
            return render_template("register.html", f=f, C=C)
        cur = db.execute("INSERT INTO users(name,email,phone,password_hash,role,created_at) VALUES(?,?,?,?,?,?)",
                         (V.clean(f["name"], 80), f["email"].strip().lower(), V.clean(f["phone"]),
                          generate_password_hash(f["password"]), f["role"], now_s()))
        if f["role"] == "donor":
            city, lat, lng = C.LOCATIONS[f["area"]]
            import random
            db.execute("INSERT INTO donors(user_id,blood_group,age,area,city,lat,lng,address,last_donation_date,available) VALUES(?,?,?,?,?,?,?,?,?,1)",
                       (cur.lastrowid, f["blood_group"], int(f["age"]), f["area"], city,
                        lat + random.uniform(-.015, .015), lng + random.uniform(-.015, .015),
                        V.clean(f.get("address"), 200), f.get("last_donation_date") or None))
        db.commit()
        flash("Account created. Please log in.", "ok")
        return redirect(url_for("auth.login"))
    return render_template("register.html", f={}, C=C)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        ip, now = request.remote_addr, time.time()
        _attempts[ip] = [t for t in _attempts.get(ip, []) if now - t < 300]
        if len(_attempts[ip]) >= C.MAX_LOGIN_ATTEMPTS:
            flash("Too many attempts. Wait a few minutes and try again.", "error")
            return render_template("login.html")
        u = get_db().execute("SELECT * FROM users WHERE email=? AND active=1", (request.form.get("email", "").strip().lower(),)).fetchone()
        if u and check_password_hash(u["password_hash"], request.form.get("password", "")):
            session.clear(); session["uid"] = u["id"]
            return redirect(url_for("auth.index"))
        _attempts[ip].append(now)
        flash("Email or password is incorrect.", "error")
    return render_template("login.html")


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("auth.login"))


@bp.route("/notifications")
def notifications():
    if not g.user: return redirect(url_for("auth.login"))
    db = get_db()
    rows = db.execute("SELECT * FROM notifications WHERE user_id=? ORDER BY id DESC LIMIT 60", (g.user["id"],)).fetchall()
    db.execute("UPDATE notifications SET is_read=1 WHERE user_id=?", (g.user["id"],)); db.commit()
    return render_template("notifications.html", rows=rows)
