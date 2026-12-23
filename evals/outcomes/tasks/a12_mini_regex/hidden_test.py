import re
import pytest
import minire

PATTERNS = [
    "abc", "a.c", "a*", "a+", "a?", "a*?", "a+?", "a??", "(ab)*", "(a|b)*c", "a|ab|abc", "(a|ab)(c|bcd)",
    "^abc", "abc$", "^$", "^a*$", "x*", "", "|a", "a|", "(|a)b", "(a*)*b", "(a*)+", "(a?)*", "(a|b)*?c",
    "a{2}", "a{2,}", "a{2,3}", "a{2,3}?", "a{0}", "a{1,1}b", "(ab){2}", "(ab){1,2}c", "a{", "a{x}", "a{,3}x"[:0] or "b{1",
    "[abc]+", "[a-c]+d", "[^abc]+", "[-a]+", "[a-]+", "[a\\-z]+", "[\\]a]+", "[\\d_]+", "[^\\s]+", "[a-cx-z0-9]*",
    "\\d+", "\\D+", "\\w+", "\\W+", "\\s+", "\\S+", "\\.", "\\*+", "a\\|b", "\\(a\\)", "\\\\", "\\$", "\\^a",
    "(a+)(b+)", "(a+|b+)*c", "(.*)b", "(.*?)b", ".*", ".+?x", "a.*b.*c", "(foo|foobar)(bar)?$", "(x+x+)+y",
    "a*a*a*b", "^(a|b)*$", "[a-z]+@[a-z]+\\.com", "\\d{3}-\\d{4}", "(\\d+)\\.(\\d+)?", "(a*?)*b",
    "((a)|(b))+", "(?:a)"[:0] or "((a))", "a$|b", "^a|b$", "(^a)", "(a$)", "a^b", "$a", "(a|b|)+c",
]
TEXTS = [
    "", "a", "b", "abc", "aaa", "aaab", "abab", "ababc", "abcd", "abcbcd", "xabcx", "foobar", "foobarbar", "foo",
    "aab", "bbbc", "c", "ac", "abbc", "123-4567", "12.5", "12.", "a b", " ", "a.b", "a*a", "a|b", "(a)", "\\", "$a", "^a",
    "joe@example.com", "xxxy", "aaaaaaaaab", "aaaa", "b a", "ab" * 4, "a" * 9 + "b", "xyz-_9", "a-z", "]a]", "ba", "aXb", "A1_",
]

def span(m):
    return None if m is None else m.span()

@pytest.mark.parametrize("pat", PATTERNS)
def test_agrees_with_re(pat):
    p = minire.compile(pat)
    r = re.compile(pat)
    for t in TEXTS:
        assert p.search(t) == span(r.search(t)), (pat, t, "search")
        assert p.match(t) == span(r.match(t)), (pat, t, "match")
        assert p.fullmatch(t) == span(r.fullmatch(t)), (pat, t, "fullmatch")

def test_dot_and_newline():
    p = minire.compile("a.b")
    assert p.search("a\nb") is None
    assert p.search("xa-b") == (1, 4)
    assert minire.compile("a[^x]b").fullmatch("a\nb") == (0, 3)
    assert minire.compile("\\s+").search("a\n\tb") == (1, 3)
    assert minire.compile("a\\nb").fullmatch("a\nb") == (0, 3)
    assert minire.compile("a\\tb").fullmatch("a\tb") == (0, 3)

def test_anchors_only_at_text_ends():
    assert minire.compile("^b").search("ab") is None
    assert minire.compile("a$").search("ab") is None
    assert minire.compile("a$").search("ba") == (1, 2)

def test_fullmatch_backtracks():
    assert minire.compile("a*ab").fullmatch("aaab") == (0, 4)
    assert minire.compile("(a|ab)(c|bcd)").fullmatch("abcd") == (0, 4)
    assert minire.compile("a*?").fullmatch("aaa") == (0, 3)
    assert minire.compile("a|ab").match("ab") == (0, 1)
    assert minire.compile("a|ab").fullmatch("ab") == (0, 2)

def test_lazy_vs_greedy():
    assert minire.compile("a+?").search("aaa") == (0, 1)
    assert minire.compile("<.+>").search("<a><b>") == (0, 6)
    assert minire.compile("<.+?>").search("<a><b>") == (0, 3)
    assert minire.compile("a{2,3}?").search("aaaa") == (0, 2)

def test_literal_brace():
    assert minire.compile("a{").fullmatch("a{") == (0, 2)
    assert minire.compile("a{x}").fullmatch("a{x}") == (0, 4)
    assert minire.compile("a{1,x}").fullmatch("a{1,x}") == (0, 6)
    assert minire.compile("{").fullmatch("{") == (0, 1)
    assert minire.compile("a{2}").fullmatch("aa") == (0, 2)

def test_empty_pattern_and_alt():
    assert minire.compile("").search("abc") == (0, 0)
    assert minire.compile("").fullmatch("") == (0, 0)
    assert minire.compile("").fullmatch("a") is None
    assert minire.compile("a|").fullmatch("") == (0, 0)

def test_empty_loop_terminates():
    assert minire.compile("(a*)*").fullmatch("aaa") == (0, 3)
    assert minire.compile("(a*)*b").search("xaab") == (1, 4)
    assert minire.compile("(a?){3}").fullmatch("aa") == (0, 2)

@pytest.mark.parametrize("bad", [
    "(", ")", "(a", "a)", "((a)", "*a", "+", "?", "(+)", "|*", "a**", "a+*", "a?*", "a*+", "a{2}*", "a{2}{3}",
    "[", "[abc", "[]", "[^]", "a\\", "\\q", "\\b", "a{3,2}", "[z-a]", "(a|*)", "{2}", "a|{1}",
])
def test_invalid(bad):
    with pytest.raises(ValueError):
        minire.compile(bad)

@pytest.mark.parametrize("ok", ["a*?", "a{2}?", "a+?", "a??", "()", "(|)", "[]a]"[:0] + "[a]", "\\]", "\\{", "a|b|c", "a{,2}"])
def test_valid(ok):
    minire.compile(ok)

def test_class_escapes_and_ranges():
    p = minire.compile("[\\]\\\\]+")
    assert p.fullmatch("]\\]") == (0, 3)
    assert minire.compile("[\\w.]+").fullmatch("ab.c_9") == (0, 6)
    assert minire.compile("[^\\d]+").search("12ab3") == (2, 4)

def test_long_input_100():
    t = "a" * 100
    assert minire.compile("a*").fullmatch(t) == (0, 100)
    assert minire.compile("(a|b)*c").search(t + "c") == (0, 101)
    assert minire.compile("x*").search(t) == (0, 0)
