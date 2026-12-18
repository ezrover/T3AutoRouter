"""CSV reading and writing.

read_rows(text) -> list of dicts keyed by the header row (first record).
  * Records are separated by "\n" or "\r\n". Fields are separated by ",".
  * A field may be wrapped in double quotes; inside quotes commas and line breaks
    are data and a doubled quote ("") is one quote character.
  * A leading UTF-8 byte order mark (﻿) is ignored.
  * Records that are completely empty lines are skipped (also in the middle).
  * A record with fewer fields than the header is padded with "" ; with more fields
    raises ValueError. Duplicate header names raise ValueError.
  * No header (empty text) -> [].

write_rows(rows, fields) -> str
  Header line with the field names, then one line per row in `fields` order, every
  line ended by "\n". A value is str() of the value, "" for None, and a missing key
  is "". A field is wrapped in double quotes (inner quotes doubled) when it contains a
  comma, a double quote or a "\n"; otherwise it is written as is.
  Reading what was written gives back the same text values.
"""
import csv
import io


def read_rows(text):
    if text.startswith("﻿"):
        text = text[1:]
    records = [r for r in csv.reader(io.StringIO(text, newline="")) if r]
    if not records:
        return []
    header = records[0]
    if len(set(header)) != len(header):
        raise ValueError("duplicate header names")
    rows = []
    for rec in records[1:]:
        if len(rec) > len(header):
            raise ValueError("too many fields")
        rows.append(dict(zip(header, rec + [""] * (len(header) - len(rec)))))
    return rows


def _cell(value):
    s = "" if value is None else str(value)
    if any(c in s for c in ',"\n'):
        s = '"' + s.replace('"', '""') + '"'
    return s


def write_rows(rows, fields):
    lines = [",".join(_cell(f) for f in fields)]
    for row in rows:
        lines.append(",".join(_cell(row.get(f)) for f in fields))
    return "".join(line + "\n" for line in lines)
