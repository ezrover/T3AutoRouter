"""Plain-text tables with wrapped cells.

render_table(rows, widths, aligns="") -> str
  rows: list of rows, each a list of strings, one per column; a row of the wrong
  length raises ValueError. widths: column content widths (ints >= 2). aligns:
  one character per column, "<" left (default), ">" right, "^" centre; a missing
  character means "<", any other character is ValueError.
  Each cell is wrapped with wrap.wrap(text, widths[i]); a row is as tall as its
  tallest cell and shorter cells are padded with blank lines. Padding is
  computed from display width (width.str_width), not len(). A centred line puts
  the extra odd column on the RIGHT.
  Layout: a border line "+" + "-" * (w + 2) + "+" ... above the table, between
  rows and below it; each content line is "| " + cell + " | " + cell + " |".
  Lines are joined with "\n" with no trailing newline. No rows gives "".
"""
from width import str_width
from wrap import wrap


def _pad(text, w, a):
    extra = w - str_width(text)
    if a == ">":
        return " " * extra + text
    if a == "^":
        left = extra // 2
        return " " * left + text + " " * (extra - left)
    return text + " " * extra


def render_table(rows, widths, aligns=""):
    if any(a not in "<>^" for a in aligns):
        raise ValueError("bad align")
    for row in rows:
        if len(row) != len(widths):
            raise ValueError("wrong number of cells")
    if not rows:
        return ""
    al = [aligns[j] if j < len(aligns) else "<" for j in range(len(widths))]
    border = "+" + "+".join("-" * (w + 2) for w in widths) + "+"
    out = [border]
    for row in rows:
        cells = [wrap(c, w) or [""] for c, w in zip(row, widths)]
        height = max(len(c) for c in cells)
        for i in range(height):
            parts = [_pad(c[i] if i < len(c) else "", widths[j], al[j]) for j, c in enumerate(cells)]
            out.append("| " + " | ".join(parts) + " |")
        out.append(border)
    return "\n".join(out)
