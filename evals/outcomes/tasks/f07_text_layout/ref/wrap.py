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

CLOSERS = set("，。！？、；：）」』】》")
OPENERS = set("（「『【《")


def _is_space(ch):
    return ch.isspace() and ch != "\u00a0"


def _split_word(word):
    chunks, cur, base = [], "", ""
    for i, ch in enumerate(word):
        if i:
            cw = char_width(ch)
            brk = False
            if word[i - 1] == "-" and i >= 2 and word[i - 2].isalnum() and ch.isalnum():
                brk = True
            elif cw != 0 and (char_width(base) == 2 or cw == 2) and ch not in CLOSERS and base not in OPENERS:
                brk = True
            if brk:
                chunks.append(cur)
                cur = ""
        cur += ch
        if char_width(ch) != 0:
            base = ch
    chunks.append(cur)
    return chunks


def _units(chunk):
    out = []
    for ch in chunk:
        if char_width(ch) == 0 and out:
            out[-1] += ch
        else:
            out.append(ch)
    return out


def wrap(text, width, first_indent="", next_indent=""):
    if type(width) is not int:
        raise ValueError("width must be an int")
    caps = (width - str_width(first_indent), width - str_width(next_indent))
    if min(caps) < 2:
        raise ValueError("width too small for the indent")
    words, cur = [], ""
    for ch in text:
        if _is_space(ch):
            if cur:
                words.append(cur)
            cur = ""
        else:
            cur += ch
    if cur:
        words.append(cur)
    atoms = []
    for k, wd in enumerate(words):
        for j, c in enumerate(_split_word(wd)):
            atoms.append((" " if (j == 0 and k > 0) else "", c))
    lines = []
    cur, curw = "", 0

    def cap():
        return caps[0] if not lines else caps[1]

    def place(chunk):
        nonlocal cur, curw
        if str_width(chunk) <= cap():
            cur, curw = chunk, str_width(chunk)
            return
        cur, curw = "", 0
        for u in _units(chunk):
            uw = str_width(u)
            if curw + uw > cap():
                lines.append(cur)
                cur, curw = "", 0
            cur += u
            curw += uw

    for sep, chunk in atoms:
        if not cur:
            place(chunk)
        elif curw + len(sep) + str_width(chunk) <= cap():
            cur += sep + chunk
            curw += len(sep) + str_width(chunk)
        else:
            lines.append(cur)
            cur, curw = "", 0
            place(chunk)
    if cur:
        lines.append(cur)
    return [(first_indent if i == 0 else next_indent) + l for i, l in enumerate(lines)]
