"""A closed window of whole Chicago days for the git-log scanners (origin_scan,
label_scan): the last N days that have ended, up to --end, so the same window
reads the same commits whenever it runs (LAW-8 三)."""
import datetime as dt
from zoneinfo import ZoneInfo

CHICAGO = ZoneInfo("America/Chicago")


def add_args(ap):
    ap.add_argument("--days", type=int, default=7, help="whole Chicago days in the window")
    ap.add_argument("--end", help="the window's last day, YYYY-MM-DD (default: yesterday in Chicago)")


def bounds(days, end=None, now=None):
    """(since, until, label): ISO times with offset for git --since/--until, the
    window being days whole Chicago days ending with end (inclusive)."""
    now = now or dt.datetime.now(CHICAGO)
    last = dt.date.fromisoformat(end) if end else now.astimezone(CHICAGO).date() - dt.timedelta(days=1)
    first = last - dt.timedelta(days=days - 1)
    since = dt.datetime.combine(first, dt.time(), CHICAGO)
    until = dt.datetime.combine(last + dt.timedelta(days=1), dt.time(), CHICAGO)
    return since.isoformat(), until.isoformat(), f"{first.isoformat()}..{last.isoformat()} America/Chicago"
