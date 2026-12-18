import json
import pytest
from jsonpos import parse, JSONParseError

def test_valid_matches_stdlib():
    docs = ['{}', '[]', '0', '-0', '-0.0', '1e3', '1E+2', '2.5e-3', '"a"', 'true', 'false', 'null', ' \t\r\n[1, 2 ,3 ]\n',
            '{"a": {"b": [1, {"c": null}]}, "d": "x"}', '"\\u00e9\\n\\t\\"\\\\\\/\\b\\f\\r"', '"\\ud83d\\ude00"', '"日本語"',
            '123456789012345678901234567890', '[1.5, -2, 0.0]', '{"a":1,"a":2}', '"\\u0041\\u0042"', '[[],[[]],{}]']
    for d in docs:
        assert parse(d) == json.loads(d), d

def test_types():
    assert type(parse("1")) is int and type(parse("1.0")) is float and type(parse("1e2")) is float
    assert parse("-0") == 0 and type(parse("-0")) is int
    assert parse('"\\ud83d\\ude00"') == "\U0001F600"
    assert parse('{"a":1,"a":2}') == {"a": 2}
    assert parse('123456789012345678901234567890') == 123456789012345678901234567890

def err(text):
    with pytest.raises(JSONParseError) as ei:
        parse(text)
    e = ei.value
    assert isinstance(e, ValueError)
    return e.offset, e.line, e.column

@pytest.mark.parametrize("text,offset", [
    ("", 0), ("   ", 3), ("\n\n", 2),
    ("[1,]", 3), ("[,1]", 1), ("{,}", 1), ('{"a":1,}', 7), ('{"a" 1}', 5), ("{1:2}", 1), ('{"a":}', 5),
    ("[1 2]", 3), ("[1", 2), ("[", 1), ("{", 1), ('{"a"', 4), ('{"a":', 5), ('{"a":1', 6),
    ("01", 1), ("[01]", 2), ("-", 1), ("-a", 1), ("1.", 2), ("1.e5", 2), ("1e", 2), ("1e+", 3), ("+1", 0), (".5", 0),
    ("1 2", 2), ("[] x", 3), ("{}}", 2), ("nul", 3), ("nulx", 3), ("trux", 3), ("True", 0), ("tru", 3), ("fals", 4),
    ("NaN", 0), ("Infinity", 0), ("-Infinity", 1), ("'a'", 0), ("// c\n1", 0), ("[1,/*x*/2]", 3),
    ('"abc', 4), ('"', 1), ('"a\nb"', 2), ('"a\tb"', 2), ('"\\', 2), ('"\\u12', 5), ('"\\u12"', 1), ('"\\x"', 1),
    ('"ab\\q"', 3), ('"\\uZZZZ"', 1), ('"\\ud800"', 1), ('"\\ud800x"', 1), ('"\\udc00"', 1), ('"\\ud800\\u0041"', 1),
    ('"\\ud800\\ud800"', 1), ('["a", "\\ud800"]', 7),
    ("\x0b1", 0), (" 1", 0), ("﻿1", 0),
])
def test_offsets(text, offset):
    assert err(text)[0] == offset

def test_line_column():
    assert err("[1,\n 2,\n x]") == (9, 3, 2)
    assert err("1\n2") == (2, 2, 1)
    assert err("[1,\n") == (4, 2, 1)
    assert err("") == (0, 1, 1)
    assert err("  \n  ") == (5, 2, 3)
    assert err('{"é": x}') == (6, 1, 7)
    assert err("[\r\n1,\r\n]") == (7, 3, 1)
    assert err('"日本" x') == (5, 1, 6)

def test_error_attrs_ctor():
    e = JSONParseError("m", 3, 1, 4)
    assert (e.offset, e.line, e.column) == (3, 1, 4)

def test_nested_depth_ok():
    s = "[" * 90 + "]" * 90
    assert parse(s) is not None
