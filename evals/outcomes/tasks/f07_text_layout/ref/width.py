"""Display width of text in a monospace terminal.

char_width(ch):
  * 0 for combining marks (unicodedata.combining(ch) != 0) and for the
    zero-width characters U+200B (space) and U+200D (joiner);
  * 2 for East Asian Wide or Fullwidth characters (unicodedata.east_asian_width
    returns "W" or "F");
  * 1 for everything else, including accented letters and the no-break space.
str_width(s, start=0) is the number of columns s occupies when it starts at
column `start`. A tab ("\t") advances to the next multiple of 4 columns
counted from column 0 of the line, so str_width("\t", 3) == 1 and
str_width("ab\tc") == 5. Other control characters have width 0.
"""
import unicodedata


def char_width(ch):
    if unicodedata.combining(ch) or ch in "\u200b\u200d":
        return 0
    if unicodedata.category(ch) == "Cc":
        return 0
    if unicodedata.east_asian_width(ch) in ("W", "F"):
        return 2
    return 1


def str_width(s, start=0):
    col = start
    for ch in s:
        if ch == "\t":
            col += 4 - col % 4
        else:
            col += char_width(ch)
    return col - start
