import unicodedata


def _cw(c):
    if unicodedata.category(c) in ("Mn", "Me", "Cf"):
        return 0
    return 2 if unicodedata.east_asian_width(c) in ("W", "F") else 1


def display_width(s):
    return sum(_cw(c) for c in s)


def _clusters(word):
    out = []
    for c in word:
        if out and _cw(c) == 0:
            out[-1] += c
        else:
            out.append(c)
    return out


def _pieces(word, width):
    pieces, cur, w = [], "", 0
    for cl in _clusters(word):
        cwid = display_width(cl)
        if cur and w + cwid > width:
            pieces.append(cur)
            cur, w = "", 0
        cur += cl
        w += cwid
    pieces.append(cur)
    return pieces


def _wrap(text, width):
    """Return list of (words list)."""
    if width < 1:
        raise ValueError("width must be >= 1")
    lines = []          # list of list of words
    cur, curw = [], 0
    for word in text.split():
        ww = display_width(word)
        if ww > width:
            if cur:
                lines.append(cur)
            ps = _pieces(word, width)
            for p in ps[:-1]:
                lines.append([p])
            cur, curw = [ps[-1]], display_width(ps[-1])
            continue
        if not cur:
            cur, curw = [word], ww
        elif curw + 1 + ww <= width:
            cur.append(word)
            curw += 1 + ww
        else:
            lines.append(cur)
            cur, curw = [word], ww
    if cur:
        lines.append(cur)
    return lines


def wrap(text, width):
    return [" ".join(ws) for ws in _wrap(text, width)]


def justify(text, width):
    lines = _wrap(text, width)
    out = []
    for i, ws in enumerate(lines):
        if i == len(lines) - 1 or len(ws) == 1:
            out.append(" ".join(ws))
            continue
        gaps = len(ws) - 1
        spaces = width - sum(display_width(w) for w in ws)
        base, extra = divmod(spaces, gaps)
        s = ws[0]
        for g, w in enumerate(ws[1:]):
            s += " " * (base + (1 if g < extra else 0)) + w
        out.append(s)
    return out
