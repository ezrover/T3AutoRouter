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


def wrap(text, width):
    raise NotImplementedError
