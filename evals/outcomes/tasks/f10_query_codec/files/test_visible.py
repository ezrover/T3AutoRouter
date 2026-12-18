from build import build_qs
from parse import parse_qs
from percent import decode, encode
from schema import coerce


def test_simple():
    assert parse_qs("?a=1&b=two%20words") == {"a": "1", "b": "two words"}
    assert decode("a%2Bb") == "a+b"
    assert encode("a b") == "a%20b"


def test_build_simple():
    assert build_qs({"a": "1"}) == "a=1"


def test_coerce_simple():
    assert coerce({"page": "3"}, {"page": int}) == {"page": 3}
