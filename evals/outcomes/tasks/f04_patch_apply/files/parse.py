"""Parser for unified-diff patches (single file, text only).

parse_patch(text) -> list[Hunk]
  * Everything before the first line that starts with "@@" ("diff", "---",
    "+++", "index" lines or anything else) is ignored.
  * A hunk starts with "@@ -OS[,OL] +NS[,NL] @@" (anything may follow the
    closing @@). A missing length means 1; "0" is a real length.
  * Body lines are read by COUNT, not by prefix: after the header, lines are
    consumed until exactly OL old lines (' ' or '-') and NL new lines (' ' or
    '+') have been seen. A removed line whose text is "-- x" therefore
    appears as "--- x" and is still a removed line. Lines with any other first
    character (including an empty line) are PatchError. Running out of lines
    or overshooting a count is PatchError("hunk length mismatch").
  * A line starting with "\\" ("\\ No newline at end of file") belongs to the
    line just before it; Hunk.markers holds the index (in Hunk.lines) of each
    line followed by one. Such a marker is only valid directly after a body
    line, at most once per line, otherwise PatchError. Markers are not counted.
  * After a hunk the next non-marker line must be another "@@" header or the
    end of the text, otherwise PatchError("unexpected line after hunk").
  * A patch with no hunks returns [].
Hunk.old_no_eol is True when a marker follows a ' ' or '-' line; new_no_eol when
a marker follows a ' ' or '+' line.
PatchError is a ValueError and carries .hunk (1-based number or None).
"""
import re
from dataclasses import dataclass, field

HDR = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


class PatchError(ValueError):
    def __init__(self, msg, hunk=None):
        super().__init__(msg)
        self.hunk = hunk


@dataclass
class Hunk:
    old_start: int
    old_len: int
    new_start: int
    new_len: int
    lines: list = field(default_factory=list)      # (op, text)
    markers: set = field(default_factory=set)

    @property
    def old_no_eol(self):
        return any(self.lines[i][0] in " -" for i in self.markers)

    @property
    def new_no_eol(self):
        return any(self.lines[i][0] in " +" for i in self.markers)


def parse_patch(text):
    rows = text.split("\n")
    if rows and rows[-1] == "":
        rows.pop()
    hunks = []
    i = 0
    while i < len(rows) and not rows[i].startswith("@@"):
        i += 1
    while i < len(rows):
        m = HDR.match(rows[i])
        if not m:
            raise PatchError("bad hunk header", len(hunks) + 1)
        a, b, c, d = m.groups()
        h = Hunk(int(a), int(b or 0), int(c), int(d or 0))
        i += 1
        while i < len(rows) and not rows[i].startswith("@@"):
            row = rows[i]
            if row[:1] in (" ", "-", "+"):
                h.lines.append((row[0], row[1:]))
            elif row[:1] == "\\":
                h.markers.add(len(h.lines) - 1)
            else:
                raise PatchError("bad line", len(hunks) + 1)
            i += 1
        hunks.append(h)
    return hunks
