import pytest

from apply import apply_patch
from parse import PatchError, parse_patch
from reverse import format_patch, reverse_patch


def test_header_defaults_and_zero_lengths():
    h = parse_patch("@@ -3 +3 @@\n-x\n+y\n")[0]
    assert (h.old_start, h.old_len, h.new_start, h.new_len) == (3, 1, 3, 1)
    h = parse_patch("@@ -0,0 +1,2 @@\n+a\n+b\n")[0]
    assert (h.old_len, h.new_len) == (0, 2)
    assert parse_patch("junk only\n") == []
    assert parse_patch("") == []


def test_removed_line_that_looks_like_a_header():
    p = "--- a/f\n+++ b/f\n@@ -1,2 +1,1 @@\n--- comment\n keep\n"
    hs = parse_patch(p)
    assert hs[0].lines == [("-", "-- comment"), (" ", "keep")]
    assert apply_patch("-- comment\nkeep\n", p) == "keep\n"
    q = "@@ -1,2 +1,2 @@\n-a\n+++b\n b\n"
    assert parse_patch(q)[0].lines == [("-", "a"), ("+", "++b"), (" ", "b")]


@pytest.mark.parametrize("p", [
    "@@ -1,2 +1,1 @@\n-a\n",                 # runs out of lines
    "@@ -1,1 +1,1 @@\n-a\n+b\n c\n",         # too many lines
    "@@ -1,1 +1,1 @@\n-a\n\n+b\n",           # empty line inside hunk
    "@@ -1,1 +1,1 @@\n-a\n+b\nstray\n",      # junk after hunk
    "@@ -1,1 +1,1 @@\n\\ No newline at end of file\n-a\n+b\n",   # marker before any line
    "@@ -1,1 +1,1 @@\n-a\n\\ x\n\\ y\n+b\n",   # two markers on one line
    "@@ bad @@\n",
    "@@ -1,1 +1,1 @@\n-a\n+b\n\n",           # blank line after hunk
])
def test_malformed(p):
    with pytest.raises(PatchError):
        parse_patch(p)
    with pytest.raises(ValueError):
        apply_patch("a\n", p)


def test_markers_parse():
    h = parse_patch("@@ -1,1 +1,1 @@\n-a\n\\ No newline at end of file\n+b\n")[0]
    assert h.markers == {0} and h.old_no_eol and not h.new_no_eol
    h = parse_patch("@@ -1,1 +1,1 @@\n a\n\\ No newline at end of file\n")[0]
    assert h.old_no_eol and h.new_no_eol


def test_multi_hunk_original_coordinates():
    text = "".join(f"l{i}\n" for i in range(1, 11))
    p = ("@@ -1,2 +1,4 @@\n l1\n+x\n+y\n l2\n"
         "@@ -5,2 +7,1 @@\n-l5\n-l6\n+Z\n"
         "@@ -9,2 +8,3 @@\n l9\n l10\n+end\n")
    got = apply_patch(text, p)
    assert got == "l1\nx\ny\nl2\nl3\nl4\nZ\nl7\nl8\nl9\nl10\nend\n"


def test_insert_after_line_and_at_start_and_empty_file():
    assert apply_patch("a\nb\n", "@@ -0,0 +1,1 @@\n+top\n") == "top\na\nb\n"
    assert apply_patch("a\nb\n", "@@ -1,0 +2,1 @@\n+mid\n") == "a\nmid\nb\n"
    assert apply_patch("a\nb\n", "@@ -2,0 +3,1 @@\n+end\n") == "a\nb\nend\n"
    assert apply_patch("", "@@ -0,0 +1,2 @@\n+a\n+b\n") == "a\nb\n"
    assert apply_patch("a\n", "@@ -1,1 +0,0 @@\n-a\n") == ""


def test_order_overlap_range():
    t = "a\nb\nc\nd\n"
    with pytest.raises(PatchError) as e:
        apply_patch(t, "@@ -3,1 +3,1 @@\n-c\n+C\n@@ -2,1 +2,1 @@\n-b\n+B\n")
    assert e.value.hunk == 2 and "hunk 2 overlaps or out of order" in str(e.value)
    with pytest.raises(PatchError, match="hunk 2 overlaps"):
        apply_patch(t, "@@ -2,2 +2,1 @@\n-b\n-c\n+X\n@@ -3,1 +2,1 @@\n-c\n+Y\n")
    with pytest.raises(PatchError, match="hunk 1 out of range"):
        apply_patch(t, "@@ -4,2 +4,2 @@\n d\n e\n")
    with pytest.raises(PatchError, match="hunk 1 out of range"):
        apply_patch(t, "@@ -9,0 +9,1 @@\n+x\n")


def test_context_mismatch_reports_line_and_does_not_partially_apply():
    t = "a\nb\nc\n"
    with pytest.raises(PatchError) as e:
        apply_patch(t, "@@ -1,1 +1,1 @@\n-a\n+A\n@@ -2,2 +2,2 @@\n b\n-X\n+C\n")
    assert str(e.value) == "hunk 2 failed at line 3" and e.value.hunk == 2
    with pytest.raises(PatchError, match="hunk 1 failed at line 1"):
        apply_patch(t, "@@ -1,1 +1,1 @@\n x\n")
    assert t == "a\nb\nc\n"


def test_no_newline_at_eof():
    t = "a\nb"
    p = "@@ -1,2 +1,2 @@\n a\n-b\n\\ No newline at end of file\n+B\n\\ No newline at end of file\n"
    assert apply_patch(t, p) == "a\nB"
    p2 = "@@ -1,2 +1,2 @@\n a\n-b\n\\ No newline at end of file\n+B\n"
    assert apply_patch(t, p2) == "a\nB\n"                               # gains the newline
    p3 = "@@ -1,2 +1,2 @@\n a\n-b\n+B\n\\ No newline at end of file\n"
    assert apply_patch("a\nb\n", p3) == "a\nB"                          # loses it
    p4 = "@@ -1,2 +1,2 @@\n a\n b\n\\ No newline at end of file\n"
    assert apply_patch("a\nb", p4) == "a\nb"                            # context line marker: both sides
    with pytest.raises(PatchError, match="hunk 1 end-of-file mismatch"):
        apply_patch("a\nb", "@@ -1,2 +1,2 @@\n a\n-b\n+B\n")           # text has no final newline, patch says it has
    with pytest.raises(PatchError, match="end-of-file mismatch"):
        apply_patch("a\nb\n", p2)                                         # patch says no newline, text has one
    with pytest.raises(PatchError, match="end-of-file mismatch"):
        apply_patch("a\nb", "@@ -2,0 +3,1 @@\n+c\n")                      # cannot append after unterminated line


def test_eof_state_untouched_by_hunks_that_do_not_reach_end():
    assert apply_patch("a\nb\nc", "@@ -1,1 +1,1 @@\n-a\n+A\n") == "A\nb\nc"
    assert apply_patch("a\nb\nc\n", "@@ -1,1 +1,2 @@\n a\n+a2\n") == "a\na2\nb\nc\n"


def test_trailing_text_after_patch_is_error_free_without_hunks():
    assert apply_patch("a\nb", "") == "a\nb"
    assert apply_patch("", "") == ""


def test_reverse_swaps_numbers_markers():
    p = "@@ -1,3 +1,2 @@\n a\n-b\n c\n"
    assert reverse_patch(p) == "@@ -1,2 +1,3 @@\n a\n+b\n c\n"
    p = "@@ -0,0 +1,2 @@\n+a\n+b\n"
    assert reverse_patch(p) == "@@ -1,2 +0,0 @@\n-a\n-b\n"
    p = "@@ -1,2 +1,2 @@\n a\n-b\n\\ No newline at end of file\n+B\n"
    assert reverse_patch(p) == "@@ -1,2 +1,2 @@\n a\n+b\n\\ No newline at end of file\n-B\n"
    assert reverse_patch("@@ -3 +3,2 @@\n-x\n+y\n+z\n") == "@@ -3,2 +3,1 @@\n+x\n-y\n-z\n"


def test_format_roundtrip():
    p = "@@ -1,2 +1,2 @@\n a\n-b\n\\ No newline at end of file\n+B\n"
    assert format_patch(parse_patch(p)) == p
    assert reverse_patch(reverse_patch(p)) == p


@pytest.mark.parametrize("text,patch", [
    ("one\ntwo\nthree\nfour\nfive\n", "@@ -1,0 +2,2 @@\n+x\n+y\n@@ -3,2 +5,1 @@\n-three\n-four\n+Q\n"),
    ("a\nb\nc", "@@ -2,2 +2,1 @@\n-b\n-c\n\\ No newline at end of file\n+z\n"),
    ("a\nb\nc\n", "@@ -3,1 +3,2 @@\n c\n+d\n"),
    ("", "@@ -0,0 +1,1 @@\n+only\n\\ No newline at end of file\n"),
    ("x\ny\n", "@@ -1,2 +0,0 @@\n-x\n-y\n"),
])
def test_apply_then_reverse_restores(text, patch):
    new = apply_patch(text, patch)
    assert apply_patch(new, reverse_patch(patch)) == text
