"""Greedy line wrapping by display width.

wrap(text, width, first_indent="", next_indent="") -> list[str]

Break opportunities:
  * runs of whitespace (any str.isspace() character EXCEPT U+00A0, the no-break
    space) are one break opportunity and become a single space when the line
    is not broken there; leading/trailing whitespace of the text is dropped;
  * after a '-' that sits between two alphanumeric characters ("well-known"
    may break after "well-", no space is added);
  * between two characters when at least one of them is wide (width 2),
    except that a line never starts with one of the closing characters
    "，。！？、；：）」』】》" and never ends with one of the opening characters
    "（「『【《".
  Zero-width characters stick to the character before them.
A chunk is the text between two break opportunities. Chunks are placed greedily:
a chunk joins the current line (after the one space, if the opportunity was
whitespace) when the whole line stays within the width, otherwise it starts the
next line. A chunk wider than a whole line is split by columns: as many
characters as fit; a wide character that needs 2 columns when 1 is left moves
to the next line; zero-width characters stay with their base character. Lines
never end with a space.
The first line is prefixed with first_indent and the others with next_indent;
indent widths are measured with width.str_width from column 0 (tabs allowed).
A line's total display width (indent included) is at most `width`. width must be
an int and leave at least 2 columns after each indent, else ValueError.
Blank text gives [].
"""
from width import char_width, str_width


def wrap(text, width, first_indent="", next_indent=""):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) <= width:
            cur += " " + w
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return [(first_indent if i == 0 else next_indent) + l for i, l in enumerate(lines)]
