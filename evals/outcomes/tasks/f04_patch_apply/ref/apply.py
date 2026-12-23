"""Apply a parsed unified diff to a text.

apply_patch(text, patch_text) -> str
  * text is split into lines on "\n"; a final "\n" is a line terminator, not an
    extra empty line ("a\nb\n" has two lines, "a\nb" also has two but no final
    newline, "" has none and counts as ending in a newline).
  * Hunks use ORIGINAL line numbers. Hunk starts are 1-based: its first old
    line is old_start. Exception: when old_len is 0 the hunk inserts AFTER line
    old_start (0 = at the very beginning). Earlier hunks never shift later ones.
  * Hunks must be ascending and non-overlapping: a hunk that starts before the
    previous one ended raises PatchError("hunk N overlaps or out of order", N).
    A hunk that runs past the end of the text raises PatchError("hunk N out of range", N).
  * Every ' ' and '-' line must equal the original line exactly, otherwise
    PatchError("hunk N failed at line L", N) with L the 1-based original line.
    Nothing is applied partially: errors raise before any result is returned.
  * End-of-file newline: when a hunk reaches the end of the original (its old
    range ends at the last line, or it inserts after the last line) its old
    side must agree with the text: old_no_eol is expected exactly when the text
    has no final newline, else PatchError("hunk N end-of-file mismatch", N).
    The result then ends in a newline unless that hunk's new_no_eol is set.
    A hunk that does not reach the end leaves the final-newline state alone.
  * An empty result is "".
"""
from parse import PatchError, parse_patch


def apply_patch(text, patch_text):
    hunks = parse_patch(patch_text)
    old = text.split("\n")
    eol = True
    if old and old[-1] == "":
        old.pop()
    elif text:
        eol = False
    out = []
    pos = 0
    new_eol = eol
    for n, h in enumerate(hunks, 1):
        start = h.old_start if h.old_len == 0 else h.old_start - 1
        if start < pos:
            raise PatchError(f"hunk {n} overlaps or out of order", n)
        if start < 0 or start + h.old_len > len(old):
            raise PatchError(f"hunk {n} out of range", n)
        out.extend(old[pos:start])
        idx = start
        for op, t in h.lines:
            if op == "+":
                out.append(t)
            else:
                if old[idx] != t:
                    raise PatchError(f"hunk {n} failed at line {idx + 1}", n)
                idx += 1
                if op == " ":
                    out.append(t)
        pos = idx
        if idx == len(old):
            if h.old_no_eol == eol:
                raise PatchError(f"hunk {n} end-of-file mismatch", n)
            new_eol = not h.new_no_eol
    out.extend(old[pos:])
    return "\n".join(out) + ("\n" if out and new_eol else "")
