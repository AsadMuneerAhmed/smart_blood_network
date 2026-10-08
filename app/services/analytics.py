from config import Config as C
from .eligibility import check
from ..utils.timeutil import parse

OPEN = ("active", "donors_contacted", "partially_fulfilled")


def stats(db):
    q = lambda sql, *a: db.execute(sql, a).fetchone()[0]
    total = q("SELECT COUNT(*) FROM requests")
    done = q("SELECT COUNT(*) FROM requests WHERE status IN ('fulfilled','completed')")
    judged = q("SELECT COUNT(*) FROM requests WHERE status NOT IN ('pending_verification','rejected','cancelled')")
    hrs = [(parse(r["fulfilled_at"]) - parse(r["created_at"])).total_seconds() / 3600
           for r in db.execute("SELECT created_at, fulfilled_at FROM requests WHERE fulfilled_at IS NOT NULL")]
    donors = db.execute("SELECT d.*, u.active FROM donors d JOIN users u ON u.id=d.user_id").fetchall()
    rt = db.execute("SELECT AVG(response_time) FROM responses WHERE response_time IS NOT NULL").fetchone()[0]
    grp = lambda col: [dict(label=r[0], n=r[1]) for r in db.execute(
        f"SELECT {col}, COUNT(*) n FROM requests GROUP BY {col} ORDER BY n DESC LIMIT 8")]
    return dict(
        total=total, active=q(f"SELECT COUNT(*) FROM requests WHERE status IN {OPEN}"),
        completed=done, critical=q(f"SELECT COUNT(*) FROM requests WHERE priority='critical' AND status IN {OPEN}"),
        pending=q("SELECT COUNT(*) FROM requests WHERE status='pending_verification'"),
        donors=len(donors), available=sum(1 for d in donors if check(d)[0]),
        donations=q("SELECT COUNT(*) FROM responses WHERE donation_confirmed=1"),
        avg_fulfil_h=round(sum(hrs) / len(hrs), 1) if hrs else 0,
        avg_resp_min=round((rt or 0) / 60, 1), rate=round(100 * done / judged) if judged else 0,
        by_group=grp("blood_group"), by_hospital=grp("hospital"), by_city=grp("city"))
