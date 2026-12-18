from slug import slugify
from store import ArticleStore


def test_slugify():
    assert slugify("Hello,  World!") == "hello-world"
    assert slugify("Crème brûlée") == "creme-brulee"
    assert slugify("!!!") == "item"


def test_duplicates():
    s = ArticleStore()
    a = s.create("Hello")
    b = s.create("hello")
    assert (s.slug_of(a), s.slug_of(b)) == ("hello", "hello-2")
    assert s.by_slug("hello-2") == (b, "hello")
