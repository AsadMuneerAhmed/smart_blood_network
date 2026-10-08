"""Blood demand prediction: 30-day moving average vs last 7 days, compared against donor supply."""
from config import Config as C
from .compatibility import donors_for
from .eligibility import check
from ..utils.timeutil import ago


def predict(db):
    supply = {g: 0 for g in C.BLOOD_GROUPS}
    donors = db.execute("SELECT d.*, u.active FROM donors d JOIN users u ON u.id=d.user_id").fetchall()
    elig = [d["blood_group"] for d in donors if check(d)[0]]
    out = []
    for g in C.BLOOD_GROUPS:
        r7 = db.execute("SELECT COALESCE(SUM(units_required),0) FROM requests WHERE blood_group=? AND created_at>=?", (g, ago(days=7))).fetchone()[0]
        r30 = db.execute("SELECT COALESCE(SUM(units_required),0) FROM requests WHERE blood_group=? AND created_at>=?", (g, ago(days=30))).fetchone()[0]
        base = r30 / (30 / 7)
        pred = round(0.6 * r7 + 0.4 * base, 1)
        sup = sum(1 for b in elig if b in donors_for(g))
        pressure = pred / max(1, sup)
        trend = "rising" if r7 > base * 1.3 and r7 >= 2 else "falling" if r7 < base * 0.6 else "steady"
        level = "High" if (pressure >= 0.5 or trend == "rising") and pred >= 2 else "Medium" if pressure >= 0.25 else "Normal"
        out.append(dict(group=g, last7=r7, avg_week=round(base, 1), predicted=pred, supply=sup, trend=trend, level=level))
    return sorted(out, key=lambda x: (x["level"] != "High", x["level"] != "Medium", -x["predicted"]))
