from datetime import datetime, timedelta
FMT = "%Y-%m-%d %H:%M:%S"


def now():
    return datetime.now()


def now_s():
    return now().strftime(FMT)


def parse(s):
    for f in (FMT, "%Y-%m-%dT%H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, f)
        except (ValueError, TypeError):
            pass
    return None


def ago(**kw):
    return (now() - timedelta(**kw)).strftime(FMT)
