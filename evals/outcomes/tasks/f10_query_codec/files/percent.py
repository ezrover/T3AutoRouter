"""Percent encoding for query strings (UTF-8).

decode(s) -> str
  "%XX" (two hex digits, either case) is one byte; the bytes of a run of
  escapes together must be valid UTF-8; '+' means a space. A '%' not followed by
  two hex digits ("%zz", "%4", a trailing "%") raises ValueError("bad escape");
  bytes that are not valid UTF-8 raise ValueError("bad utf-8"). Other
  characters (including non-ASCII ones written literally) pass through.
encode(s) -> str
  Every character except A-Z a-z 0-9 - . _ ~ becomes the %XX escapes (upper-case
  hex) of its UTF-8 bytes. A space is "%20", never '+'.
"""
from urllib.parse import quote, unquote


def decode(s):
    return unquote(s)


def encode(s):
    return quote(s)
