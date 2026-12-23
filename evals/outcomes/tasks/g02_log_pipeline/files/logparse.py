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


def parse_line(line):
    raise NotImplementedError
