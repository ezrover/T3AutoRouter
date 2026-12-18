"""Format and reverse patches.

format_patch(hunks) -> str: each hunk as "@@ -OS,OL +NS,NL @@" (both lengths
always written, even 1) followed by its lines (op + text) and, after each line
whose index is in Hunk.markers, the line "\\ No newline at end of file". Every
output line ends in "\n". No file header lines are written.

reverse_patch(patch_text) -> str: the patch that undoes this one. In every
hunk '+' and '-' swap, the old and new start/length pairs swap, and markers stay
attached to their lines (a marker after a '+' line then follows a '-' line).
For any text T and valid patch P, apply_patch(apply_patch(T, P), reverse_patch(P)) == T.
"""
from parse import Hunk, parse_patch


def format_patch(hunks):
    out = []
    for h in hunks:
        out.append(f"@@ -{h.old_start},{h.old_len} +{h.new_start},{h.new_len} @@\n")
        for i, (op, t) in enumerate(h.lines):
            out.append(op + t + "\n")
            if i in h.markers:
                out.append("\\ No newline at end of file\n")
    return "".join(out)


def reverse_patch(patch_text):
    flip = {"+": "-", "-": "+", " ": " "}
    hunks = [Hunk(h.new_start, h.new_len, h.old_start, h.old_len,
                  [(flip[op], t) for op, t in h.lines], set(h.markers))
             for h in parse_patch(patch_text)]
    return format_patch(hunks)
