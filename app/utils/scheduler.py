import threading, time, logging
from .. import db as dbm
from ..services import notifier


def start(app):
    def loop():
        while True:
            time.sleep(app.config["SCHEDULER_INTERVAL"])
            try:
                con = dbm.connect(app.config["DATABASE"])
                notifier.tick(con)
                con.close()
            except Exception:
                logging.exception("scheduler tick failed")
    threading.Thread(target=loop, daemon=True, name="escalation").start()
