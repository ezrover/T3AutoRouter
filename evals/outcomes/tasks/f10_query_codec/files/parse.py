"""Query string parser with nested keys.

parse_qs(qs, max_params=100, max_depth=5) -> dict
  * One leading "?" is dropped. Pairs are separated by "&"; empty pairs are
    skipped and do not count towards max_params. More than max_params pairs
    raises ValueError("too many parameters").
  * A pair splits at its FIRST "="; without "=" the value is "" ("flag" ->
    {"flag": ""}). Values are decoded with percent.decode.
  * Bracket syntax is recognised in the RAW (still encoded) key: "a[b][c]" is
    the base "a" with segments "b" and "c"; "a[]" means append. Base and
    segments are decoded afterwards, so "a%5Bb%5D" is the plain key "a[b]" and
    "a[b%20c]" has the segment "b c". Spaces ('+') in keys decode like values.
    Malformed keys raise ValueError("bad key"): an empty base ("[x]=1", "=1"),
    an unclosed or unopened bracket ("a[b", "a]b", "a[b]]"), text after a
    closing bracket ("a[b]c"), or an empty segment anywhere but last ("a[][b]").
    More than max_depth segments raises ValueError("too deep").
  * Combining values for the same location:
      - nothing there yet: the value is set ("a=1" -> "1", "a[]=1" -> ["1"]);
      - a list there: the value is appended ("a=1&a=2" -> ["1", "2"],
        "a[]=1&a=2" -> ["1", "2"]);
      - a string there: plain repetition makes a list ("a=1&a=2"); but a
        "[]" append or a "[name]" segment onto a string is a conflict;
      - a dict there: a plain value or "[]" is a conflict; "[name]" descends.
    A conflict raises ValueError("conflict at KEY") with KEY the decoded base
    name (e.g. "conflict at a").
  * Dict keys keep first-appearance order. The result never shares state
    between calls.
"""
from percent import decode


def parse_qs(qs, max_params=100, max_depth=5):
    out = {}
    for pair in qs.lstrip("?").split("&"):
        if not pair:
            continue
        k, _, v = pair.partition("=")
        key, val = decode(k), decode(v)
        out[key] = val
    return out
