"""Demo data:  python seed.py   (resets the database)"""
import os, random
from datetime import timedelta
from werkzeug.security import generate_password_hash
from config import Config as C
from app import db as dbm
from app.utils.timeutil import now, FMT



def seed(reset=True):
    random.seed(7)
    if reset and os.path.exists(C.DATABASE): os.remove(C.DATABASE)
    dbm.init_db(C.DATABASE)
    db = dbm.connect(C.DATABASE)
    T = lambda dt: dt.strftime(FMT)


    def user(name, email, phone, pw, role):
        return db.execute("INSERT INTO users(name,email,phone,password_hash,role,created_at) VALUES(?,?,?,?,?,?)",
                          (name, email, phone, generate_password_hash(pw), role, T(now()))).lastrowid


    user("Admin", "admin@demo.com", "0300-0000001", "admin123", "admin")
    user("Coordinator", "coord@demo.com", "0300-0000002", "coord123", "coordinator")
    req_id = user("Ayesha Requester", "requester@demo.com", "0300-0000003", "req123", "requester")
    past_id = user("Past Requesters", "past@demo.com", "0300-0000004", "past123", "requester")
    karachi = [a for a, v in C.LOCATIONS.items() if v[0] == "Karachi"]
    weights = {"O+": 30, "B+": 25, "A+": 20, "AB+": 6, "O-": 6, "A-": 5, "B-": 6, "AB-": 2}
    first = ["Ali", "Sara", "Hamza", "Fatima", "Usman", "Zainab", "Bilal", "Hira", "Omar", "Maryam", "Kashif", "Noor", "Asad", "Iqra", "Daniyal"]
    donor_ids = []
    for i in range(46):
        area = "Saddar" if i == 0 else random.choice(karachi) if i < 40 else random.choice(list(C.LOCATIONS))
        city, lat, lng = C.LOCATIONS[area]
        bg = "B+" if i < 3 else random.choices(list(weights), list(weights.values()))[0]
        uid = user(f"{random.choice(first)} {chr(65 + i % 26)}.", "donor@demo.com" if i == 0 else f"donor{i}@demo.com",
                   f"0301-{1000000 + i}", "donor123", "donor")
        last = None if random.random() < .3 else T(now() - timedelta(days=random.randint(25 if i > 5 else 120, 320)))
        unavailable = random.random() < .08 and i > 5
        db.execute("INSERT INTO donors VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                   (uid, bg, random.randint(19, 55), area, city, lat + random.uniform(-.02, .02), lng + random.uniform(-.02, .02),
                    f"House {i}, {area}", last, 0 if unavailable else 1, None, random.randint(0, 6)))
        donor_ids.append(uid)

    # 28 historical requests over the last 30 days (for analytics + forecasting)
    for i in range(28):
        h = random.choice(C.HOSPITALS[:5]); bg = random.choices(list(weights), list(weights.values()))[0]
        created = now() - timedelta(days=random.uniform(0.3, 29), hours=random.randint(0, 5))
        if i < 8 : created = now() - timedelta(days=random.uniform(0.2, 6.5)); bg = "O+" if i < 5 else bg
        units = random.randint(1, 4); status = random.choices(["completed", "fulfilled", "expired", "cancelled"], [60, 15, 15, 10])[0]
        done = status in ("completed", "fulfilled")
        ful = created + timedelta(hours=random.uniform(1, 9)) if done else None
        rid = db.execute(
            "INSERT INTO requests(requester_id,patient_name,blood_group,units_required,units_arranged,hospital,city,lat,lng,required_before,"
            "urgency,priority,description,summary,contact_phone,verification_status,hospital_verified,status,radius_km,wave,last_wave_at,created_at,fulfilled_at)"
            " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (past_id, f"Patient {i}", bg, units, units if done else 0, h[0], h[1], h[2], h[3], T(created + timedelta(hours=12)),
             random.choice(["normal", "urgent", "critical"]), random.choice(["normal", "urgent", "critical"]), "Historical demo request",
             f"{bg} blood needed at {h[0]}: {units} unit(s).", "0300-0000003", "verified", 1, status, 10, 1, T(created), T(created), T(ful) if ful else None)).lastrowid
        for k in range(units if done else 1):
            db.execute("INSERT INTO responses(request_id,donor_id,match_score,distance_km,response_status,notified_at,response_time,donation_confirmed,confirm_token,confirmed_at,wave)"
                       " VALUES(?,?,?,?,?,?,?,?,?,?,1)", (rid, donor_ids[(i * 3 + k) % 40 + 1], round(random.uniform(70, 96), 1), round(random.uniform(1, 12), 1),
                        "accepted" if done else "declined", T(created), random.randint(90, 1500), 1 if done else 0, f"seed{i}{k}", T(ful) if ful else None))

    # one live demo request waiting for coordinator verification
    h = C.HOSPITALS[0]; rb = now() + timedelta(hours=6)
    db.execute("INSERT INTO requests(requester_id,patient_name,blood_group,units_required,hospital,city,lat,lng,required_before,urgency,priority,description,summary,contact_phone,radius_km,created_at)"
               " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
               (req_id, "Imran Khan", "B+", 2, h[0], h[1], h[2], h[3], T(rb), "urgent", "urgent",
                "B+ blood urgently required at Civil Hospital. Two units required within six hours for surgery.",
                "B+ blood needed at Civil Hospital Karachi: 2 unit(s), by today (surgery case).", "0300-0000003", C.START_RADIUS_KM, T(now())))
    db.commit()
    print("Seeded. Logins: admin@demo.com/admin123  coord@demo.com/coord123  requester@demo.com/req123  donor@demo.com/donor123")
    db.close()


if __name__ == "__main__":
    seed()
