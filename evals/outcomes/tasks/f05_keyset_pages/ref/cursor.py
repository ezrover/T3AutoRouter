"""Opaque page cursors.

A cursor remembers the sort key of the last item of a page and the filters of
the query that produced it:
  encode_cursor(key, filters) -> str     key = (score, name, id), filters = (tag, min_score, max_score)
  decode_cursor(text) -> (key, filters)  both returned as tuples
The text is URL-safe base64 (alphabet A-Z a-z 0-9 - _) of compact JSON
{"k": [...], "f": [...]} WITHOUT '=' padding. decode_cursor accepts the text
without padding and raises InvalidCursor (a ValueError) for anything else: not
a string, bad base64, bad JSON, wrong shape, or wrong types (score and id must
be ints that are not bool, name a str, tag a str or null, min_score and
max_score ints or null).
"""
import base64
import json


class InvalidCursor(ValueError):
    pass


def _int(v):
    return type(v) is int


def encode_cursor(key, filters):
    raw = json.dumps({"k": list(key), "f": list(filters)}, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def decode_cursor(text):
    if not isinstance(text, str):
        raise InvalidCursor("cursor must be a string")
    try:
        if not text or any(c not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_" for c in text):
            raise ValueError
        raw = base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))
        data = json.loads(raw.decode("utf-8"))
        k, f = data["k"], data["f"]
        if not (isinstance(k, list) and len(k) == 3 and isinstance(f, list) and len(f) == 3):
            raise ValueError
        if not (_int(k[0]) and isinstance(k[1], str) and _int(k[2])):
            raise ValueError
        if not ((f[0] is None or isinstance(f[0], str)) and all(x is None or _int(x) for x in f[1:])):
            raise ValueError
    except (ValueError, KeyError, TypeError):
        raise InvalidCursor("invalid cursor") from None
    return tuple(k), tuple(f)
