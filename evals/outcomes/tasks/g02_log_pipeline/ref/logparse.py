"""Parse one log line.

parse_line(line) -> (epoch_seconds, level, message) or None

Line shape:  YYYY-MM-DD HH:MM:SS LEVEL message
  * Leading and trailing whitespace is ignored. Date and time are separated by one
    space; fields after the time are separated by whitespace.
  * LEVEL is a word, optionally wrapped in one pair of square brackets
    ("[WARN]"); an unbalanced bracket makes the line invalid. It is case
    insensitive and returned upper case. Accepted: DEBUG, INFO, WARN, WARNING,
    ERR, ERROR. WARNING is returned as "WARN" and ERR as "ERROR". Anything else
    makes the line invalid.
  * message is the rest of the line after the whitespace that follows LEVEL
    (internal whitespace kept, trailing whitespace removed). It may be empty ("").
  * The timestamp is UTC. epoch_seconds is an int (seconds since 1970-01-01).
    Impossible calendar values (month 13, Feb 30, hour 24, second 60, year 0000)
    make the line invalid. Only ASCII digits count, with exactly 4/2/2/2/2/2 digits.
  * Invalid lines return None; this function never raises for str input.
"""
import re
from datetime import datetime, timezone

_RE = re.compile(
    r"^([0-9]{4})-([0-9]{2})-([0-9]{2}) ([0-9]{2}):([0-9]{2}):([0-9]{2})"
    r"\s+(?:\[([A-Za-z]+)\]|([A-Za-z]+))(?:\s+(.*))?$",
    re.S,
)
_LEVELS = {"DEBUG": "DEBUG", "INFO": "INFO", "WARN": "WARN", "WARNING": "WARN",
           "ERR": "ERROR", "ERROR": "ERROR"}


def parse_line(line):
    m = _RE.match(line.strip())
    if not m:
        return None
    level = _LEVELS.get((m.group(7) or m.group(8)).upper())
    if level is None:
        return None
    try:
        dt = datetime(*(int(m.group(i)) for i in range(1, 7)), tzinfo=timezone.utc)
    except ValueError:
        return None
    return int(dt.timestamp()), level, (m.group(9) or "").rstrip()
