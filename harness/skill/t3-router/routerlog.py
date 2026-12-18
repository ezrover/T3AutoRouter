"""Daily activity log of the router: one JSON object per line in LOG_DIR/YYYY-MM-DD.jsonl (local date).

Everything the router does lands here: the prompt, its reasoning, each tool call, the thread it started, how
that thread ended, and what the daily self-improvement agent changed. The logs hold private prompts, so they
live outside the repository (default: the router cache) and are never committed. Logging never raises."""
import json, os, time
from datetime import datetime, timedelta
from pathlib import Path

LIMIT = 20000  # characters kept per text field; a longer one is cut and marked


def log_dir(cache):
    return Path(os.environ.get("T3_ROUTER_LOG_DIR") or Path(cache) / "logs")


def clip(value):
    if isinstance(value, str) and len(value) > LIMIT:
        return value[:LIMIT] + f"...[cut, {len(value) - LIMIT} more characters]"
    if isinstance(value, dict):
        return {k: clip(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [clip(v) for v in value]
    return value


def write(cache, kind, **data):
    """Append one event to today's log. Returns True when written."""
    if os.environ.get("T3_ROUTER_LOG") == "off":
        return False
    try:
        now = datetime.now().astimezone()
        folder = log_dir(cache)
        folder.mkdir(parents=True, exist_ok=True)
        line = json.dumps({"ts": now.isoformat(timespec="seconds"), "kind": kind, **clip(data)},
                          ensure_ascii=False, default=str)
        with open(folder / f"{now:%Y-%m-%d}.jsonl", "a", encoding="utf-8") as f:
            f.write(line + "\n")
        return True
    except (OSError, TypeError, ValueError):
        return False  # a log is a record, never a reason to fail a launch


def read_day(cache, day):
    """All events logged on `day` (YYYY-MM-DD), oldest first. Unreadable lines are skipped."""
    events = []
    try:
        for line in (log_dir(cache) / f"{day}.jsonl").read_text(encoding="utf-8").splitlines():
            try:
                events.append(json.loads(line))
            except ValueError:
                continue
    except OSError:
        pass
    return events


def days(cache):
    """Dates that have a log, oldest first."""
    try:
        return sorted(p.stem for p in log_dir(cache).glob("????-??-??.jsonl"))
    except OSError:
        return []


def previous_day():
    return (datetime.now().astimezone() - timedelta(days=1)).strftime("%Y-%m-%d")


def prune(cache, keep_days=None):
    """Delete day logs older than keep_days (default 90, T3_ROUTER_LOG_DAYS). Returns the dates removed."""
    keep = int(keep_days or os.environ.get("T3_ROUTER_LOG_DAYS") or 90)
    cutoff = (datetime.now().astimezone() - timedelta(days=keep)).strftime("%Y-%m-%d")
    gone = []
    for day in days(cache):
        if day < cutoff:
            try:
                (log_dir(cache) / f"{day}.jsonl").unlink()
                gone.append(day)
            except OSError:
                pass
    return gone
