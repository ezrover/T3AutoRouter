import pytest
from textfmt import display_width, wrap, justify

def test_width():
    assert display_width("abc") == 3
    assert display_width("") == 0
    assert display_width("日本") == 4
    assert display_width("é") == 1
    assert display_width("ａｂ") == 4
    assert display_width("👍") == 2
    assert display_width("a​b") == 2
    assert display_width("한글") == 4
    assert display_width("ｱ") == 1      # halfwidth katakana

def test_wrap_ascii():
    assert wrap("the quick brown fox jumps", 10) == ["the quick", "brown fox", "jumps"]
    assert wrap("  a   b \n c\t d ", 3) == ["a b", "c d"]
    assert wrap("", 5) == [] and wrap("  \n ", 5) == []
    assert wrap("abc def", 7) == ["abc def"]
    assert wrap("abc def", 6) == ["abc", "def"]

def test_wrap_cjk_cells():
    assert wrap("日本 語語 abc", 5) == ["日本", "語語", "abc"]
    assert wrap("日本 語 ab", 7) == ["日本 語", "ab"]

def test_wrap_long_word_pieces():
    assert wrap("abcdefghij", 4) == ["abcd", "efgh", "ij"]
    assert wrap("abcdefghij z", 4) == ["abcd", "efgh", "ij z"]
    assert wrap("ab abcdefgh", 4) == ["ab", "abcd", "efgh"]
    assert wrap("a abcde b", 4) == ["a", "abcd", "e b"]

def test_wrap_long_cjk_and_combining():
    assert wrap("日本語日本語", 4) == ["日本", "語日", "本語"]
    assert wrap("日本語", 5) == ["日本", "語"]
    assert wrap("aébc", 2) == ["aé", "bc"]
    assert wrap("abcdéf", 3) == ["abc", "déf"]
    assert wrap("日本", 1) == ["日", "本"]
    assert wrap("a日b", 1) == ["a", "日", "b"]

def test_justify_basic():
    assert justify("the quick brown fox jumps over", 12) == ["the    quick", "brown    fox", "jumps over"]

def test_justify_distribution():
    # width 10, words a b c: spaces = 7 over 2 gaps -> 4,3 (left gets extra)
    assert justify("a b c ddddddddd", 10) == ["a    b   c", "ddddddddd"]
    assert justify("ab cd ef ghijklm", 11) == ["ab   cd  ef", "ghijklm"]
    assert justify("a b c d e ffffffff", 12) == ["a  b  c  d e", "ffffffff"]

def test_justify_exact_widths():
    out = justify("日本 語語 abc defg hi jk lmnop qr stuv wx", 9)
    for line in out[:-1]:
        assert display_width(line) == 9
    assert out[-1] == out[-1].strip()

def test_justify_cjk():
    out = justify("日本 語 abc 語語語 x", 9)
    assert justify("日本 語 abc", 8) == ["日本  語", "abc"]

def test_justify_single_word_and_last_line_untouched():
    assert justify("hello", 20) == ["hello"]
    assert justify("abcdefghij kl", 4) == ["abcd", "efgh", "ij", "kl"]
    assert justify("a bb ccccccc d", 7) == ["a    bb", "ccccccc", "d"]

def test_justify_empty_and_errors():
    assert justify("   ", 4) == []
    for f in (wrap, justify):
        with pytest.raises(ValueError):
            f("abc", 0)
        with pytest.raises(ValueError):
            f("", -1)

def test_justify_combining():
    out = justify("éé ab c", 6)
    assert display_width(out[0]) == 6
