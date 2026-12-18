"""Greedy text wrapping.

wrap(text, width) -> list of lines (no newline characters, no trailing spaces)
  * width < 1 raises ValueError.
  * Paragraphs are separated by one or more blank lines (lines empty or only
    whitespace). Inside a paragraph, line breaks count as ordinary spaces and
    runs of whitespace collapse to one space.
  * Output has a single "" entry between two paragraphs, none at the start or end.
  * Words are packed greedily: a word goes on the current line if the line plus one
    space plus the word is at most width characters.
  * A word longer than width is broken into pieces of exactly width characters
    (the current line is closed first); the short last piece stays as the current
    line and later words may join it.
  * Empty or all-whitespace text gives [].
"""
import re


def _wrap_paragraph(words, width):
    lines, line = [], ""
    for w in words:
        if len(w) > width:
            if line:
                lines.append(line)
            while len(w) > width:
                lines.append(w[:width])
                w = w[width:]
            line = w
        elif not line:
            line = w
        elif len(line) + 1 + len(w) <= width:
            line += " " + w
        else:
            lines.append(line)
            line = w
    if line:
        lines.append(line)
    return lines


def wrap(text, width):
    if width < 1:
        raise ValueError("width must be >= 1")
    out = []
    for para in re.split(r"\n[ \t\r\f\v]*\n", text.strip()):
        words = para.split()
        if not words:
            continue
        if out:
            out.append("")
        out.extend(_wrap_paragraph(words, width))
    return out
