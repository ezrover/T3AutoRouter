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


def _split_key(raw, max_depth):
    i = raw.find("[")
    base, rest = (raw, "") if i == -1 else (raw[:i], raw[i:])
    if base == "" or "]" in base:
        raise ValueError("bad key")
    segs = []
    while rest:
        if rest[0] != "[":
            raise ValueError("bad key")
        j = rest.find("]")
        if j == -1 or "[" in rest[1:j]:
            raise ValueError("bad key")
        segs.append(rest[1:j])
        rest = rest[j + 1:]
    if "" in segs[:-1]:
        raise ValueError("bad key")
    if len(segs) > max_depth:
        raise ValueError("too deep")
    return base, segs


def _conflict(name):
    return ValueError(f"conflict at {name}")


def _assign(root, base, segs, val):
    name = decode(base)
    holder, key = root, name
    for seg in segs:
        if seg == "":
            if key not in holder:
                holder[key] = []
            elif not isinstance(holder[key], list):
                raise _conflict(name)
            holder[key].append(val)
            return
        if key not in holder:
            holder[key] = {}
        elif not isinstance(holder[key], dict):
            raise _conflict(name)
        holder, key = holder[key], decode(seg)
    if key not in holder:
        holder[key] = val
        return
    cur = holder[key]
    if isinstance(cur, list):
        cur.append(val)
    elif isinstance(cur, str):
        holder[key] = [cur, val]
    else:
        raise _conflict(name)


def parse_qs(qs, max_params=100, max_depth=5):
    if qs.startswith("?"):
        qs = qs[1:]
    pairs = [p for p in qs.split("&") if p]
    if len(pairs) > max_params:
        raise ValueError("too many parameters")
    out = {}
    for pair in pairs:
        raw, _, v = pair.partition("=")
        base, segs = _split_key(raw, max_depth)
        _assign(out, base, segs, decode(v))
    return out
