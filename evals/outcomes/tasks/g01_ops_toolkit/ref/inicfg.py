"""Tiny INI reader.

Format
  * Blank lines are skipped. A line whose first non-blank character is ";" or "#"
    is a comment.
  * "[name]" starts a section (name is stripped). Keys before any section belong to
    the section "".
  * "key = value": split at the first "=", key and value are stripped. Lines
    without "=" are ignored. A repeated key in a section: the last one wins.
  * Values. If the value starts with a double quote and has a closing quote, the
    value is the text between the quotes, verbatim (";" and "#" included), and
    anything after the closing quote is ignored. Otherwise (after the value is
    stripped) an inline comment starts at the first ";" or "#" that follows
    whitespace and is removed with the whitespace before it: "a ; b" -> "a",
    "x = 1 # note" -> "1". A marker not preceded by whitespace is part of the
    value: "color = #fff" -> "#fff", "a;b" -> "a;b". An unterminated quote is
    kept literally.

parse_sections(text) -> {section: {key: value}}, in file order. A declared section
  with no keys appears as {}. Section "" appears only if it has keys.
parse(text) -> flat dict: keys of section "" under their own name, others as
  "section.key". Must equal the flattened parse_sections result.
"""
import re

_COMMENT = re.compile(r"\s[;#]")


def _value(v):
    if v.startswith('"'):
        j = v.find('"', 1)
        if j != -1:
            return v[1:j]
    m = _COMMENT.search(v)
    if m:
        v = v[: m.start()]
    return v.strip()


def parse_sections(text):
    out = {}
    section = ""
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line[0] in ";#":
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip()
            out.setdefault(section, {})
            continue
        if "=" not in line:
            continue
        k, v = line.split("=", 1)
        out.setdefault(section, {})[k.strip()] = _value(v.strip())
    return out


def parse(text):
    flat = {}
    for section, items in parse_sections(text).items():
        for k, v in items.items():
            flat[f"{section}.{k}" if section else k] = v
    return flat
