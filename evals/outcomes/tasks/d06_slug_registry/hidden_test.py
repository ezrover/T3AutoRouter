import pytest
from registry import SlugRegistry
from slug import slugify
from store import ArticleStore


@pytest.mark.parametrize("text,want", [
    ("Straße", "stra-e"), ("Crème brûlée", "creme-brulee"), ("ﬁne ﬂour", "fine-flour"),
    ("  --Hello__World--  ", "hello-world"), ("日本語", "item"), ("", "item"),
    ("A" * 30, "a" * 20), ("my long title with dash here", "my-long-title-with-d"),
    ("abcdefghij klmnopqrstuvw", "abcdefghij-klmnopqrs"), ("abcdefghijklmnopqrs tuv", "abcdefghijklmnopqrs"),
    ("Ünïcödé 42", "unicode-42"), ("x²", "x2"),
])
def test_slugify(text, want):
    assert slugify(text) == want


def test_slugify_max_len_param():
    assert slugify("hello world", 8) == "hello-wo"
    assert slugify("hello wor", 6) == "hello"      # trailing '-' removed after cut


def test_long_titles_collide_and_suffix_fits():
    r = SlugRegistry()
    got = [r.claim(i, "x" * 30) for i in range(3)]
    assert got == ["x" * 20, "x" * 18 + "-2", "x" * 18 + "-3"]
    assert all(len(g) <= 20 for g in got)
    for i in range(3, 12):
        s = r.claim(i, "x" * 30)
        assert len(s) <= 20
    assert r.slug_of(11) == "x" * 17 + "-12"
    assert len({r.slug_of(i) for i in range(12)}) == 12


def test_truncated_base_trailing_dash_removed_before_suffix():
    r = SlugRegistry()
    r.claim(1, "abcdefghijklmnopq rs")      # 'abcdefghijklmnopq-rs' (20)
    s = r.claim(2, "abcdefghijklmnopq rs")
    assert s == "abcdefghijklmnopq-2"      # base cut to 18 -> 'abcdefghijklmnopq-' -> strip '-'
    assert len(s) <= 20


def test_smallest_free_suffix_reused_after_release():
    r = SlugRegistry()
    r.claim("a", "Post"), r.claim("b", "Post"), r.claim("c", "Post")
    r.release("b")
    assert r.claim("d", "Post") == "post-2"
    assert r.lookup("post-2") == "d" and r.lookup("post-3") == "c"


def test_natural_slug_that_looks_like_suffix_is_respected():
    r = SlugRegistry()
    r.claim(1, "Post 2")                     # 'post-2'
    r.claim(2, "Post")                       # 'post'
    assert r.claim(3, "Post") == "post-3"


def test_reserved():
    r = SlugRegistry()
    assert r.claim(1, "Admin") == "admin-2"
    assert r.claim(2, "NEW") == "new-2"
    assert r.claim(3, "Admin") == "admin-3"
    assert r.claim(4, "api") == "api-2"
    assert r.claim(5, "Administrator") == "administrator"


def test_reclaim_same_title_is_stable():
    r = SlugRegistry()
    r.claim(1, "Hello")
    assert r.claim(2, "Hello") == "hello-2"
    assert r.claim(2, "Hello") == "hello-2"
    assert r.claim(1, "Hello") == "hello"
    assert r.lookup("hello") == 1 and r.lookup("hello-2") == 2


def test_rename_releases_old_only_after_new_chosen():
    r = SlugRegistry()
    r.claim(1, "Alpha")
    r.claim(2, "Beta")
    assert r.claim(1, "Beta") == "beta-2"
    assert r.lookup("alpha") is None
    assert r.claim(3, "Alpha") == "alpha"


def test_rename_moves_to_lower_suffix_when_free():
    r = SlugRegistry()
    r.claim(1, "Hello")
    r.claim(2, "Hello")
    r.claim(3, "Hello")
    r.release(1)
    assert r.claim(3, "Hello") == "hello"      # 'hello' now free: owner re-computes
    assert r.lookup("hello-3") is None


def test_release_missing_ok_and_max_len_validation():
    r = SlugRegistry()
    r.release("nobody")
    with pytest.raises(ValueError):
        SlugRegistry(7)
    SlugRegistry(8)


def test_store_retitle_without_change_keeps_url():
    s = ArticleStore()
    a = s.create("Hello")
    b = s.create("Hello")
    assert s.retitle(a, "Hello") == "hello"
    assert s.retitle(b, "Hello") == "hello-2"
    assert s.by_slug("hello") == (a, "Hello")


def test_store_delete_frees_slug():
    s = ArticleStore()
    a = s.create("Hello")
    b = s.create("Hello")
    s.delete(a)
    assert s.by_slug("hello") is None
    assert s.retitle(b, "Hello") == "hello"
    assert s.create("Hello") and s.slug_of(3) == "hello-2"


def test_small_max_len():
    r = SlugRegistry(8)
    got = [r.claim(i, "abcdefghijkl") for i in range(3)]
    assert got == ["abcdefgh", "abcdef-2", "abcdef-3"]
