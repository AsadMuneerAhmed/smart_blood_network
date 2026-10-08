import os
BASE = os.path.abspath(os.path.dirname(__file__))


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-change-me")
    DATABASE = os.environ.get("DATABASE", os.path.join(BASE, "instance", "blood.db"))
    PRODUCTION = os.environ.get("PRODUCTION") == "1"
    DEMO_MODE = os.environ.get("DEMO_MODE", "1") == "1"   # show demo logins + auto-seed fake data
    AUTO_TICK = True                                      # escalation runs on web requests (needs no thread)
    SESSION_COOKIE_SECURE = os.environ.get("PRODUCTION") == "1"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"

    # eligibility
    MIN_AGE, MAX_AGE, GAP_DAYS = 18, 65, 90
    # notification waves / escalation
    WAVE_FIRST, WAVE_NEXT = 5, 10
    WAVE_WAIT_SECONDS = 60           # lower to 20 for a live demo
    START_RADIUS_KM, RADIUS_STEP_KM, MAX_RADIUS_KM = 10, 5, 40
    SCHEDULER_INTERVAL = 15          # seconds
    # misuse prevention
    MAX_REQUESTS_PER_DAY = 5
    DUP_WINDOW_HOURS, DUP_SIMILARITY = 24, 0.8
    MAX_LOGIN_ATTEMPTS = 8

    DISCLAIMER = ("Final medical eligibility must be confirmed by qualified "
                  "healthcare staff or the receiving blood bank.")
    BLOOD_GROUPS = ["O-", "O+", "A-", "A+", "B-", "B+", "AB-", "AB+"]

    LOCATIONS = {  # area -> (city, lat, lng)
        "Saddar": ("Karachi", 24.8607, 67.0104), "Clifton": ("Karachi", 24.8138, 67.0300),
        "DHA": ("Karachi", 24.8008, 67.0647), "Gulshan-e-Iqbal": ("Karachi", 24.9215, 67.0920),
        "North Nazimabad": ("Karachi", 24.9400, 67.0400), "Korangi": ("Karachi", 24.8300, 67.1300),
        "Malir": ("Karachi", 24.8930, 67.1980), "Gulistan-e-Jauhar": ("Karachi", 24.9180, 67.1300),
        "Nazimabad": ("Karachi", 24.9120, 67.0300), "Landhi": ("Karachi", 24.8550, 67.2000),
        "Gulberg": ("Lahore", 31.5204, 74.3587), "Model Town": ("Lahore", 31.4830, 74.3260),
        "F-8": ("Islamabad", 33.7100, 73.0300), "G-10": ("Islamabad", 33.6800, 73.0100),
    }
    HOSPITALS = [  # name, city, lat, lng
        ("Civil Hospital Karachi", "Karachi", 24.8570, 67.0100),
        ("Jinnah Postgraduate Medical Centre", "Karachi", 24.8512, 67.0425),
        ("Aga Khan University Hospital", "Karachi", 24.8920, 67.0750),
        ("Indus Hospital", "Karachi", 24.8097, 67.1010),
        ("Liaquat National Hospital", "Karachi", 24.8920, 67.0500),
        ("Mayo Hospital", "Lahore", 31.5750, 74.3100),
        ("PIMS Hospital", "Islamabad", 33.7060, 73.0500),
    ]
