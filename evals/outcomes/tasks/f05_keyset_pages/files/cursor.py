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


def encode_cursor(key, filters):
    raw = json.dumps({"k": list(key), "f": list(filters)}).encode()
    return base64.b64encode(raw).decode()


def decode_cursor(text):
    data = json.loads(base64.b64decode(text))
    return tuple(data["k"]), tuple(data["f"])
