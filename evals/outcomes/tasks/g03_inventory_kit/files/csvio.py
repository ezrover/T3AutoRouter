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


def read_rows(text):
    lines = text.split("\n")
    header = lines[0].split(",")
    rows = []
    for line in lines[1:]:
        if line:
            rows.append(dict(zip(header, line.split(","))))
    return rows
