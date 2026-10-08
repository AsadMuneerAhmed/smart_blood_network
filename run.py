"""Run:  python run.py   ->  http://127.0.0.1:5000"""
import os
from app import create_app
from app.utils.scheduler import start

app = create_app()

if __name__ == "__main__":
    app.config["AUTO_TICK"] = False
    start(app)  # local mode: background escalation + expiry thread
    app.run(host=os.environ.get("HOST", "127.0.0.1"), port=5000, debug=False, use_reloader=False)
