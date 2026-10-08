# Smart Blood & Emergency Donor Network

Flask + SQLite. Only dependency is Flask (qrcode is optional).

## Run
    pip install -r requirements.txt
    python seed.py        # demo data (resets DB)
    python run.py         # http://127.0.0.1:5000

Demo logins: admin@demo.com/admin123, coord@demo.com/coord123, requester@demo.com/req123, donor@demo.com/donor123
(donors: donor1@demo.com ... donor45@demo.com / donor123)

## Demo script (5 minutes)
1. requester: New request (B+, Civil Hospital, urgent). Duplicate submit is blocked.
2. coordinator: Verification queue -> Verify. Top 5 donors are notified (see terminal log for simulated SMS/email).
3. Open request: Smart match preview (scores + "Not Eligible"), live map, status stepper.
4. donor (donor@demo.com): Accept -> QR code. Requester now sees contact details (hidden before).
5. coordinator: paste code in "Confirm donation" -> units update -> Fulfilled. Requester: Mark completed.
6. Escalation: Admin -> "Run escalation now" (or set WAVE_WAIT_SECONDS=20 in config.py) -> next 10 donors / radius grows.
7. Dashboard: stats, charts, demand forecast. Admin: reports, disable users.

## Layout
    app/services/  compatibility, eligibility, matcher, ai_features, forecasting, privacy, notifier, request_manager, analytics
    app/routes/    auth, requester, donor, coordinator, admin, api
    app/utils/     decorators, validators, scheduler (background escalation thread), timeutil
    config.py      all tunables (waves, radius, 90-day rule, hospitals, areas)

## Notes
- Email/SMS are simulated: logged in the terminal and stored as in-app notifications.
- Maps/charts load Leaflet/Chart.js from CDN (needs internet). Everything else works offline.
- Final medical eligibility must be confirmed by qualified healthcare staff (shown in every footer).

## Deploy (public link)
See DEPLOY.md. Env vars: SECRET_KEY (random), PRODUCTION=1 (secure cookies + HSTS), DEMO_MODE=1 (fake demo data + login hint; set 0 to hide).
Start command: `gunicorn wsgi:app --workers 1 --threads 4 --timeout 60` (keep 1 worker: SQLite + escalation timer).
