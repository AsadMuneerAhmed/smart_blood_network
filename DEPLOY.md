# Deploy on Render (free, HTTPS link)
1. Push this folder to a PUBLIC GitHub repo (render.yaml is included).
2. render.com -> New -> Blueprint (or Web Service) -> connect the repo.
   Web Service settings if not using the blueprint:
   - Build: pip install -r requirements.txt
   - Start: gunicorn wsgi:app --workers 1 --threads 4 --timeout 60
   - Env: SECRET_KEY=<long random>, PRODUCTION=1, DEMO_MODE=1
3. Wait for "Live", open the https://....onrender.com link. First load after idle takes ~1 minute (free plan sleeps).
   The database is re-created with fake demo data automatically after a restart.

# Alternative: PythonAnywhere
Bash: git clone <repo>; cd <repo>; pip install --user -r requirements.txt
Web tab -> Manual config -> WSGI file:
    import sys, os
    sys.path.insert(0, '/home/USERNAME/REPO')
    os.environ['SECRET_KEY'] = 'long-random-string'
    os.environ['PRODUCTION'] = '1'
    from wsgi import app as application
Reload. Link: https://USERNAME.pythonanywhere.com
