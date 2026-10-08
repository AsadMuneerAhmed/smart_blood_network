import re
from config import Config as C
from .timeutil import parse, now
from datetime import timedelta

EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE = re.compile(r"^\+?\d[\d\- ]{8,14}$")


def clean(s, n=200):
    return (s or "").strip()[:n]


def validate_registration(f):
    e = []
    if len(clean(f.get("name"))) < 2: e.append("Enter your full name.")
    if not EMAIL.match(clean(f.get("email"))): e.append("Enter a valid email address.")
    if not PHONE.match(clean(f.get("phone"))): e.append("Enter a valid phone number (e.g. 0300-1234567).")
    if len(f.get("password", "")) < 6: e.append("Password must be at least 6 characters.")
    if f.get("role") not in ("requester", "donor"): e.append("Choose a valid account type.")
    if f.get("role") == "donor":
        if f.get("blood_group") not in C.BLOOD_GROUPS: e.append("Choose your blood group.")
        if f.get("area") not in C.LOCATIONS: e.append("Choose your area.")
        try:
            a = int(f.get("age", ""))
            if not C.MIN_AGE <= a <= C.MAX_AGE: e.append(f"Donors must be {C.MIN_AGE}-{C.MAX_AGE} years old.")
        except ValueError:
            e.append("Enter your age as a number.")
        if f.get("last_donation_date") and not parse(f["last_donation_date"]): e.append("Invalid last donation date.")
    return e


def validate_request(f):
    e = []
    if f.get("blood_group") not in C.BLOOD_GROUPS: e.append("Choose a blood group.")
    try:
        if not 1 <= int(f.get("units", "")) <= 10: e.append("Units must be between 1 and 10.")
    except ValueError:
        e.append("Enter units as a number.")
    try:
        if not 0 <= int(f.get("hospital", "")) < len(C.HOSPITALS): e.append("Choose a hospital.")
    except ValueError:
        e.append("Choose a hospital.")
    rb = parse(f.get("required_before"))
    if not rb: e.append("Enter the time blood is required by.")
    elif rb < now(): e.append("Required time must be in the future.")
    elif rb > now() + timedelta(days=14): e.append("Required time must be within 14 days.")
    if not PHONE.match(clean(f.get("contact_phone"))): e.append("Enter a valid contact phone number.")
    if f.get("urgency") not in ("normal", "urgent", "critical"): e.append("Choose urgency.")
    if len(clean(f.get("patient_name"))) < 2: e.append("Enter the patient name.")
    if len(clean(f.get("description"), 1000)) < 10: e.append("Add a short description (at least 10 characters).")
    return e
