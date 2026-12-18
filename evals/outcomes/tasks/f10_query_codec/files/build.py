"""Query string builder, the inverse of parse.parse_qs.

build_qs(obj) -> str  (obj is a dict)
  * Pairs are joined with "&". Keys of every dict are visited in sorted order
    (plain string comparison of the raw keys); list items keep their order.
  * A nested dict value produces "k[sub]=v"; a list produces "k[]=v" per item;
    a dict inside a dict nests further ("a[b][c]=v"); a list may contain
    scalars only (a dict or list inside a list raises ValueError).
  * Scalars: str as is, int as its decimal text, bool as "true"/"false" (check
    bool before int), None is skipped entirely (no pair). Anything else raises
    TypeError. Empty lists and dicts produce no pairs.
  * Each key part (base and segments) and each value is escaped with
    percent.encode, so brackets and '&', '=' inside names are safe:
    {"a[b]": "x y"} -> "a%5Bb%5D=x%20y".
  * Every dict key, at any depth, must be a non-empty string (else ValueError). The result of
    parse_qs(build_qs(d)) equals d for dicts of strings, non-empty lists of
    strings and nested dicts of those.
"""
from percent import encode


def build_qs(obj):
    parts = []
    for k, v in obj.items():
        parts.append(f"{k}={v}")
    return "&".join(parts)
