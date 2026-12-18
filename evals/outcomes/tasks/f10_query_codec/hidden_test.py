import pytest

from build import build_qs
from parse import parse_qs
from percent import decode, encode
from schema import coerce


@pytest.mark.parametrize("s,want", [
    ("a%2Bb", "a+b"), ("a+b", "a b"), ("%41%62", "Ab"), ("%e2%82%AC", "€"), ("caf%C3%A9", "café"),
    ("日本", "日本"), ("a%20b+c", "a b c"), ("", ""), ("100%25", "100%"), ("%E6%97%A5x", "日x"),
])
def test_decode(s, want):
    assert decode(s) == want


@pytest.mark.parametrize("s,msg", [
    ("%zz", "bad escape"), ("%4", "bad escape"), ("abc%", "bad escape"), ("%", "bad escape"), ("%G1", "bad escape"),
    ("%+1", "bad escape"), ("%-1", "bad escape"), ("%e2%82", "bad utf-8"), ("%FF", "bad utf-8"), ("%C3", "bad utf-8"),
    ("%C0%80", "bad utf-8"),
])
def test_decode_errors(s, msg):
    with pytest.raises(ValueError, match=msg):
        decode(s)


def test_encode():
    assert encode("a b") == "a%20b"
    assert encode("AZaz09-._~") == "AZaz09-._~"
    assert encode("é€/&=[]+") == "%C3%A9%E2%82%AC%2F%26%3D%5B%5D%2B"
    assert encode("日") == "%E6%97%A5" and encode("") == ""
    assert encode("*'()!") == "%2A%27%28%29%21"


def test_parse_flat():
    assert parse_qs("?a=1&b=two%20words&c") == {"a": "1", "b": "two words", "c": ""}
    assert parse_qs("a=1&&b=2&") == {"a": "1", "b": "2"}
    assert parse_qs("a=b=c&d=") == {"a": "b=c", "d": ""}
    assert parse_qs("") == {} and parse_qs("?") == {} and parse_qs("&&") == {}
    assert parse_qs("a+b=c+d") == {"a b": "c d"}
    assert parse_qs("??a=1") == {"?a": "1"}
    assert list(parse_qs("z=1&a=2&m=3")) == ["z", "a", "m"]


def test_parse_repeats_and_lists():
    assert parse_qs("a=1&a=2&a=3") == {"a": ["1", "2", "3"]}
    assert parse_qs("a[]=1&a[]=2") == {"a": ["1", "2"]}
    assert parse_qs("a[]=1") == {"a": ["1"]}
    assert parse_qs("a[]=1&a=2") == {"a": ["1", "2"]}
    assert parse_qs("a=1&a=2&a[]=3") == {"a": ["1", "2", "3"]}


def test_parse_nested():
    assert parse_qs("f[status]=open&f[owner][name]=ann&f[owner][id]=7") == \
        {"f": {"status": "open", "owner": {"name": "ann", "id": "7"}}}
    assert parse_qs("a[b][]=1&a[b][]=2&a[c]=3") == {"a": {"b": ["1", "2"], "c": "3"}}
    assert parse_qs("a[b]=1&a[b]=2") == {"a": {"b": ["1", "2"]}}
    assert parse_qs("a[]=") == {"a": [""]}
    assert parse_qs("a[ ]=1") == {"a": {" ": "1"}}


def test_brackets_recognised_before_decoding():
    assert parse_qs("a%5Bb%5D=1") == {"a[b]": "1"}
    assert parse_qs("a%5B%5D=1&a%5B%5D=2") == {"a[]": ["1", "2"]}
    assert parse_qs("a[b%20c]=1") == {"a": {"b c": "1"}}
    assert parse_qs("a[b%5D]=1") == {"a": {"b]": "1"}}
    assert parse_qs("%5Bx%5D=1") == {"[x]": "1"}
    assert parse_qs("a[b+c]=%5B1%5D") == {"a": {"b c": "[1]"}}
    assert parse_qs("k%C3%A9y[%C3%A9]=%C3%BC") == {"kéy": {"é": "ü"}}


@pytest.mark.parametrize("qs", ["[x]=1", "=1", "a[b=1", "a]b=1", "a[b]]=1", "a[b]c=1", "a[][b]=1", "a[b[c]]=1", "[]=1", "a[b][]x=1"])
def test_bad_keys(qs):
    with pytest.raises(ValueError, match="bad key"):
        parse_qs(qs)


def test_depth_and_param_limits():
    assert parse_qs("a[b][c][d][e][f]=1") == {"a": {"b": {"c": {"d": {"e": {"f": "1"}}}}}}
    with pytest.raises(ValueError, match="too deep"):
        parse_qs("a[b][c][d][e][f][g]=1")
    assert parse_qs("a[b][c]=1", max_depth=2) == {"a": {"b": {"c": "1"}}}
    with pytest.raises(ValueError, match="too deep"):
        parse_qs("a[b][c]=1", max_depth=1)
    assert parse_qs("a[]=1", max_depth=1) == {"a": ["1"]}
    assert len(parse_qs("&".join(f"k{i}=1" for i in range(100)))) == 100
    with pytest.raises(ValueError, match="too many parameters"):
        parse_qs("&".join(f"k{i}=1" for i in range(101)))
    assert parse_qs("&&a=1&&b=2&&", max_params=2) == {"a": "1", "b": "2"}
    with pytest.raises(ValueError, match="too many parameters"):
        parse_qs("a=1&b=2&c=3", max_params=2)


@pytest.mark.parametrize("qs,name", [
    ("a=1&a[b]=2", "a"), ("a[b]=1&a=2", "a"), ("a[]=1&a[b]=2", "a"), ("a[b]=1&a[]=2", "a"),
    ("a=1&a[]=2", "a"), ("a[b]=1&a[b][c]=2", "a"), ("x[y]=1&x[y][z]=2", "x"), ("a%20b=1&a+b[c]=2", "a b"),
])
def test_conflicts(qs, name):
    with pytest.raises(ValueError, match=f"conflict at {name}$"):
        parse_qs(qs)


def test_parse_returns_fresh_objects():
    a = parse_qs("x[]=1")
    a["x"].append("2")
    assert parse_qs("x[]=1") == {"x": ["1"]}


def test_parse_bad_escapes_propagate():
    for qs in ("a=%zz", "%zz=1", "a[%4]=1", "a=%FF"):
        with pytest.raises(ValueError):
            parse_qs(qs)


def test_build():
    assert build_qs({"b": "2", "a": "1"}) == "a=1&b=2"
    assert build_qs({"a": {"z": "1", "b": {"c": "2"}}, "t": ["x", "y z"]}) == "a[b][c]=2&a[z]=1&t[]=x&t[]=y%20z"
    assert build_qs({"n": 5, "t": True, "f": False, "z": None, "neg": -3}) == "f=false&n=5&neg=-3&t=true"
    assert build_qs({"a[b]": "x y", "k&=": "é"}) == "a%5Bb%5D=x%20y&k%26%3D=%C3%A9"
    assert build_qs({"B": "1", "a": "2", "_": "3"}) == "B=1&_=3&a=2"
    assert build_qs({"a": [], "b": {}, "c": {"d": []}}) == ""
    assert build_qs({"l": ["1", None, 2, False]}) == "l[]=1&l[]=2&l[]=false"
    assert build_qs({}) == ""
    assert build_qs({"é": {"ü": "x"}}) == "%C3%A9[%C3%BC]=x"


@pytest.mark.parametrize("bad", [{"a": 1.5}, {"a": object()}, {"a": ["x", 2.0]}, {"a": {"b": b"x"}}])
def test_build_type_errors(bad):
    with pytest.raises(TypeError):
        build_qs(bad)


@pytest.mark.parametrize("bad", [{"": "x"}, {1: "x"}, {"a": {"": "x"}}, {"a": [{"b": 1}]}, {"a": [["x"]]}, {"a": {2: "x"}}])
def test_build_value_errors(bad):
    with pytest.raises(ValueError):
        build_qs(bad)


@pytest.mark.parametrize("d", [
    {"a": "1", "b": "x y&z=[1]"},
    {"a": {"b": {"c": "é"}}, "l": ["1", "2", "3"]},
    {"a[b]": "1", "a": {"b]": "2"}},
    {"k[]": ["1"], "k": ["2"]},
    {"x": {"y": ["", "a b"]}},
    {"日本": {"語": "値"}},
    {"a b": "c+d", "e%20f": "%41"},
])
def test_roundtrip(d):
    assert parse_qs(build_qs(d)) == d


def test_coerce_types():
    schema = {"page": int, "debug": bool, "q": str, "ids": [int], "tags": [str], "flags": [bool]}
    got = coerce({"page": "-03", "debug": "TRUE", "q": "a b", "ids": ["1", "2"], "tags": "solo", "flags": ["0", "False", "1"]}, schema)
    assert got == {"page": -3, "debug": True, "q": "a b", "ids": [1, 2], "tags": ["solo"], "flags": [False, False, True]}
    assert coerce({}, schema) == {}
    assert coerce({"debug": "0"}, schema) == {"debug": False}
    assert coerce({"ids": "7"}, schema) == {"ids": [7]}
    assert coerce({"page": "-0"}, schema) == {"page": 0}


@pytest.mark.parametrize("val", ["+5", " 5", "5 ", "12\n", "1.0", "1_0", "", "-", "--1", "٣", "0x10", "5e2"])
def test_coerce_bad_int(val):
    with pytest.raises(ValueError, match="^page: bad int$"):
        coerce({"page": val}, {"page": int})
    with pytest.raises(ValueError, match="^ids: bad int$"):
        coerce({"ids": ["1", val]}, {"ids": [int]})


@pytest.mark.parametrize("val", ["yes", "", "2", "tru", "true ", "on"])
def test_coerce_bad_bool(val):
    with pytest.raises(ValueError, match="^debug: bad bool$"):
        coerce({"debug": val}, {"debug": bool})


def test_coerce_shape_errors():
    with pytest.raises(ValueError, match="^page: given more than once or nested$"):
        coerce({"page": ["1", "2"]}, {"page": int})
    with pytest.raises(ValueError, match="^q: given more than once or nested$"):
        coerce({"q": {"a": "b"}}, {"q": str})
    with pytest.raises(ValueError, match="^ids: given more than once or nested$"):
        coerce({"ids": {"a": "1"}}, {"ids": [int]})


def test_coerce_error_order():
    with pytest.raises(ValueError, match="^unknown parameter b$"):
        coerce({"z": "x", "b": "1", "page": "oops"}, {"page": int, "z": str})
    with pytest.raises(ValueError, match="^a: bad int$"):
        coerce({"b": "x", "a": "x"}, {"b": int, "a": int})


def test_end_to_end():
    qs = "?page=2&ids[]=1&ids[]=2&q=a%2Bb&debug=1"
    got = coerce(parse_qs(qs), {"page": int, "ids": [int], "q": str, "debug": bool})
    assert got == {"page": 2, "ids": [1, 2], "q": "a+b", "debug": True}
