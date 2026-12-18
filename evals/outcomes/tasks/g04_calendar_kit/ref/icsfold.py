"""Content-line folding as used by .ics files (limits count UTF-8 bytes).

fold(line, limit=75) -> str
  A line of at most `limit` bytes comes back unchanged. A longer line is cut greedily
  into pieces: the first piece holds at most `limit` bytes, every later piece at most
  limit - 1 bytes (it is written after a leading space, which counts toward the
  limit). A multi-byte character is never split. Pieces are joined with "\r\n ".
  limit < 5 raises ValueError. A line containing "\r" or "\n" raises ValueError.

unfold(text) -> str
  Removes every "\r\n" that is directly followed by one space or one tab, together
  with that single space or tab. Other text is untouched.
"""


import re


def fold(line, limit=75):
    if limit < 5:
        raise ValueError("limit too small")
    if "\r" in line or "\n" in line:
        raise ValueError("line must not contain line breaks")
    if len(line.encode("utf-8")) <= limit:
        return line
    pieces, cur, size, room = [], [], 0, limit
    for ch in line:
        n = len(ch.encode("utf-8"))
        if size + n > room:
            pieces.append("".join(cur))
            cur, size, room = [], 0, limit - 1
        cur.append(ch)
        size += n
    pieces.append("".join(cur))
    return "\r\n ".join(pieces)


def unfold(text):
    return re.sub(r"\r\n[ \t]", "", text)
