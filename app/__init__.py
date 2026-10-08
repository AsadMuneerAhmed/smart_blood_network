import os, secrets, logging, time
from flask import Flask, g, session, request, abort, render_template
from config import Config
from werkzeug.middleware.proxy_fix import ProxyFix
from . import db as dbm


def _token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return session["csrf"]


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    os.makedirs(os.path.dirname(Config.DATABASE), exist_ok=True)
    dbm.init_db(Config.DATABASE)
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)   # correct IP/https behind a host proxy
    if Config.DEMO_MODE:                                                  # fresh host: create fake demo data once
        con = dbm.connect(Config.DATABASE); n = con.execute("SELECT COUNT(*) FROM users").fetchone()[0]; con.close()
        if n == 0:
            from seed import seed
            seed(reset=False)
    app.teardown_appcontext(dbm.close_db)
    last = [0.0]
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    app.jinja_env.globals["csrf_token"] = _token

    @app.before_request
    def _load():
        g.user = None
        if session.get("uid"):
            g.user = dbm.get_db().execute("SELECT * FROM users WHERE id=? AND active=1", (session["uid"],)).fetchone()
            if not g.user: session.clear()
        if request.method == "POST" and (not session.get("csrf") or request.form.get("csrf_token") != session["csrf"]):
            abort(400)

    @app.before_request
    def _auto_tick():                      # replaces the background thread on hosts that only run web workers
        if app.config["AUTO_TICK"] and time.time() - last[0] > 20:
            last[0] = time.time()
            try:
                from .services import notifier
                con = dbm.connect(Config.DATABASE); notifier.tick(con); con.close()
            except Exception:
                logging.exception("auto tick failed")

    @app.after_request
    def _security_headers(resp):
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Referrer-Policy"] = "same-origin"
        resp.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self' 'unsafe-inline' https://unpkg.com https://cdn.jsdelivr.net; "
            "style-src 'self' 'unsafe-inline' https://unpkg.com https://fonts.googleapis.com; font-src https://fonts.gstatic.com; "
            "img-src 'self' data: https://unpkg.com https://*.tile.openstreetmap.org; connect-src 'self'; frame-ancestors 'none'")
        if Config.PRODUCTION:
            resp.headers["Strict-Transport-Security"] = "max-age=31536000"
        return resp

    @app.context_processor
    def _ctx():
        n = 0
        if g.get("user"):
            n = dbm.get_db().execute("SELECT COUNT(*) FROM notifications WHERE user_id=? AND is_read=0", (g.user["id"],)).fetchone()[0]
        return dict(disclaimer=Config.DISCLAIMER, demo_mode=Config.DEMO_MODE, unread=n,
                    steps=["pending_verification", "active", "donors_contacted", "partially_fulfilled", "fulfilled", "completed"])

    from .routes import auth, requester, donor, coordinator, admin, api
    for m in (auth, requester, donor, coordinator, admin, api):
        app.register_blueprint(m.bp)

    for code, msg in ((400, "Request could not be verified. Reload the page and try again."), (403, "You don't have access to this page."),
                      (404, "Page not found."), (500, "Something went wrong on our side. Please try again.")):
        app.register_error_handler(code, lambda e, c=code, m=msg: (render_template("error.html", code=c, msg=m), c))
    return app
