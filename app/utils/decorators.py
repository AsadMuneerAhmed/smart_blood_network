from functools import wraps
from flask import g, redirect, url_for, abort, flash

STAFF = ("coordinator", "admin")


def login_required(f):
    @wraps(f)
    def w(*a, **k):
        if not g.user:
            flash("Please log in first.", "error")
            return redirect(url_for("auth.login"))
        return f(*a, **k)
    return w


def role_required(*roles):
    def deco(f):
        @wraps(f)
        @login_required
        def w(*a, **k):
            if g.user["role"] not in roles:
                abort(403)
            return f(*a, **k)
        return w
    return deco
