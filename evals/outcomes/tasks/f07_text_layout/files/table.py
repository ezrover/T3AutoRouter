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


def render_table(rows, widths, aligns=""):
    out = []
    border = "+" + "+".join("-" * (w + 2) for w in widths) + "+"
    for row in rows:
        cells = [wrap(c, w) or [""] for c, w in zip(row, widths)]
        height = max(len(c) for c in cells)
        out.append(border)
        for i in range(height):
            parts = []
            for j, c in enumerate(cells):
                text = c[i] if i < len(c) else ""
                parts.append(text.ljust(widths[j]))
            out.append("| " + " | ".join(parts) + " |")
    out.append(border)
    return "\n".join(out)
