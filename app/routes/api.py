from flask import Blueprint, jsonify, g, abort
from config import Config as C
from ..db import get_db
from ..services import analytics, forecasting
from ..utils.decorators import login_required, STAFF

bp = Blueprint("api", __name__, url_prefix="/api")


@bp.route("/stats")
@login_required
def stats():
    if g.user["role"] not in STAFF: abort(403)
    return jsonify(analytics.stats(get_db()))


@bp.route("/forecast")
@login_required
def forecast():
    if g.user["role"] not in STAFF: abort(403)
    return jsonify(forecasting.predict(get_db()))


@bp.route("/request/<int:rid>/geo")
@login_required
def geo(rid):
    """Hospital + approximate donor positions (area centres only, never exact addresses)."""
    db = get_db()
    r = db.execute("SELECT * FROM requests WHERE id=?", (rid,)).fetchone()
    if not r: abort(404)
    if g.user["role"] not in STAFF and r["requester_id"] != g.user["id"]: abort(403)
    donors = []
    for s in db.execute("SELECT s.response_status st, s.distance_km km, s.donor_id, d.area FROM responses s "
                        "JOIN donors d ON d.user_id=s.donor_id WHERE s.request_id=?", (rid,)):
        city, lat, lng = C.LOCATIONS[s["area"]]
        donors.append(dict(code=f"D-{s['donor_id']}", status=s["st"], km=s["km"], lat=lat, lng=lng, area=s["area"]))
    return jsonify(hospital=dict(name=r["hospital"], lat=r["lat"], lng=r["lng"]), radius_km=r["radius_km"], donors=donors)
