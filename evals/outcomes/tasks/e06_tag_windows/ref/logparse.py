"""Log line parsing.

Line format: "<ts> <service> <tag> free text..." where ts is an integer.
Blank lines and lines starting with '#' are skipped.
"""
from collections import namedtuple

Event = namedtuple("Event", "ts service tag")


def parse_lines(lines):
    events = []
    append = events.append
    for n, line in enumerate(lines, 1):
        parts = line.split(None, 3)
        if not parts or parts[0].startswith("#"):
            continue
        if len(parts) < 3:
            raise ValueError(f"line {n}: expected at least 3 fields")
        try:
            ts = int(parts[0])
        except ValueError:
            raise ValueError(f"line {n}: bad timestamp {parts[0]!r}")
        append(Event(ts, parts[1], parts[2]))
    return events
