import sqlite3
from flask import g, current_app

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL,
  phone TEXT NOT NULL, password_hash TEXT NOT NULL,
  role TEXT NOT NULL CHECK(role IN ('requester','donor','coordinator','admin')),
  active INTEGER DEFAULT 1, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS donors(
  user_id INTEGER PRIMARY KEY REFERENCES users(id), blood_group TEXT NOT NULL, age INTEGER NOT NULL,
  area TEXT NOT NULL, city TEXT NOT NULL, lat REAL, lng REAL, address TEXT,
  last_donation_date TEXT, available INTEGER DEFAULT 1, unavailable_until TEXT,
  total_donations INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS requests(
  id INTEGER PRIMARY KEY AUTOINCREMENT, requester_id INTEGER NOT NULL REFERENCES users(id),
  patient_name TEXT, blood_group TEXT NOT NULL, units_required INTEGER NOT NULL,
  units_arranged INTEGER DEFAULT 0, hospital TEXT NOT NULL, city TEXT NOT NULL, lat REAL, lng REAL,
  required_before TEXT NOT NULL, urgency TEXT, priority TEXT, description TEXT, summary TEXT,
  contact_phone TEXT, verification_status TEXT DEFAULT 'pending', hospital_verified INTEGER DEFAULT 0,
  status TEXT DEFAULT 'pending_verification', radius_km REAL, wave INTEGER DEFAULT 0,
  last_wave_at TEXT, created_at TEXT NOT NULL, fulfilled_at TEXT);
CREATE TABLE IF NOT EXISTS responses(
  id INTEGER PRIMARY KEY AUTOINCREMENT, request_id INTEGER NOT NULL REFERENCES requests(id),
  donor_id INTEGER NOT NULL REFERENCES users(id), match_score REAL, distance_km REAL,
  response_status TEXT DEFAULT 'notified', notified_at TEXT, response_time INTEGER,
  donation_confirmed INTEGER DEFAULT 0, confirm_token TEXT, confirmed_at TEXT, wave INTEGER,
  UNIQUE(request_id, donor_id));
CREATE TABLE IF NOT EXISTS notifications(
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, request_id INTEGER,
  message TEXT NOT NULL, channel TEXT DEFAULT 'in-app', is_read INTEGER DEFAULT 0, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS reports(
  id INTEGER PRIMARY KEY AUTOINCREMENT, request_id INTEGER NOT NULL, reporter_id INTEGER NOT NULL,
  reason TEXT NOT NULL, status TEXT DEFAULT 'open', created_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS ix_req_status ON requests(status);
CREATE INDEX IF NOT EXISTS ix_resp_req ON responses(request_id);
"""


def connect(path):
    con = sqlite3.connect(path, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    return con


def get_db():
    if "db" not in g:
        g.db = connect(current_app.config["DATABASE"])
    return g.db


def close_db(_=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(path):
    con = connect(path)
    con.executescript(SCHEMA)
    con.commit()
    con.close()
