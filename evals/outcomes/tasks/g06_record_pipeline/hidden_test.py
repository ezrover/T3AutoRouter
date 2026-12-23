import itertools

import pytest

import batcher
import dedupe
import flatten
import sortkeys
import validate


# ---- part 1: flatten / unflatten
def test_part1_flatten_basic():
    assert flatten.flatten({"a": {"b": [1, {"c": 2}]}}) == {"a.b[0]": 1, "a.b[1].c": 2}
    assert flatten.flatten([1, [2, 3], {"x": []}]) == {"[0]": 1, "[1][0]": 2, "[1][1]": 3, "[2].x": []}
    assert flatten.flatten({"a": {}, "b": [], "c": None, "d": 0, "e": ""}) == {
        "a": {}, "b": [], "c": None, "d": 0, "e": ""}
    assert flatten.flatten({}) == {} and flatten.flatten([]) == {}
    assert list(flatten.flatten({"b": 1, "a": {"z": 1, "y": 2}})) == ["b", "a.z", "a.y"]
    assert flatten.flatten({"a": [[1], []]}) == {"a[0][0]": 1, "a[1]": []}


@pytest.mark.parametrize("bad", [5, "x", None, {"a.b": 1}, {"": 1}, {"a[0]": 1}, {"a]": 1}, {1: "x"},
                                 {"ok": {"bad.key": 1}}, {"ok": [{"b[": 1}]}])
def test_part1_flatten_rejects(bad):
    with pytest.raises(ValueError):
        flatten.flatten(bad)


def test_part1_unflatten_basic():
    assert flatten.unflatten({"a.b[0]": 1, "a.b[1].c": 2}) == {"a": {"b": [1, {"c": 2}]}}
    assert flatten.unflatten({"[0]": 1, "[1].x": 2}) == [1, {"x": 2}]
    assert flatten.unflatten({}) == {}
    assert flatten.unflatten({"a": {}, "b": [], "c": None}) == {"a": {}, "b": [], "c": None}
    assert flatten.unflatten({"[0][0]": "x", "[0][1]": "y"}) == [["x", "y"]]
    assert flatten.unflatten({"a[1]": "b", "a[0]": "a"}) == {"a": ["a", "b"]}   # order of paths is free


@pytest.mark.parametrize("flat", [
    {"": 1}, {"a..b": 1}, {"a.": 1}, {".a": 1}, {"a[x]": 1}, {"a[01]": 1}, {"a[-1]": 1}, {"a[1": 1},
    {"a]": 1}, {"a[0]b": 1}, {"a.[0]": 1}, {"[": 1},
    {"a[1]": 1}, {"a[0]": 1, "a[2]": 2}, {"[1]": 1},
    {"a": 1, "a.b": 2}, {"a.b": 1, "a": 2}, {"a[0]": 1, "a[0].x": 2},
    {"a.b": 1, "a[0]": 2}, {"a[0].x": 1, "a[0][0]": 2}, {"a": 1, "[0]": 2},
])
def test_part1_unflatten_rejects(flat):
    with pytest.raises(ValueError):
        flatten.unflatten(flat)


def test_part1_roundtrip():
    for obj in ({"a": {"b": [1, {"c": [2, [3, {}]]}], "d": []}, "e": None},
                [{"x": 1}, [], [[1, 2], 3]], {"k": [{"a": {"b": {"c": 1}}}]}):
        assert flatten.unflatten(flatten.flatten(obj)) == obj


# ---- part 2: dedupe
def test_part2_normalised_keys_and_positions():
    recs = [{"n": "Bob", "v": 1}, {"n": " bob ", "v": 2}, {"n": "Al", "v": 3}, {"n": "BOB", "v": 4}]
    first = dedupe.dedupe(recs, ["n"])
    assert first == [recs[0], recs[2]] and first[0] is recs[0]
    last = dedupe.dedupe(recs, ["n"], keep="last")
    assert last == [recs[3], recs[2]] and last[0] is recs[3]
    assert dedupe.dedupe(recs, ["n"], "first") == first


def test_part2_last_keeps_first_position():
    recs = [{"k": "A", "i": 0}, {"k": "B", "i": 1}, {"k": "a", "i": 2}, {"k": "b", "i": 3}, {"k": "C", "i": 4}]
    assert [r["i"] for r in dedupe.dedupe(recs, ["k"], keep="last")] == [2, 3, 4]
    assert [r["i"] for r in dedupe.dedupe(recs, ["k"], keep="first")] == [0, 1, 4]


def test_part2_missing_none_and_types():
    recs = [{"id": 1}, {"x": 2}, {"id": None}, {"id": "1"}, {"id": 1}]
    got = dedupe.dedupe(recs, ["id"])
    assert got == [{"id": 1}, {"x": 2}, {"id": "1"}]
    assert dedupe.dedupe([{"s": "Straße"}, {"s": "STRASSE"}], ["s"]) == [{"s": "Straße"}]
    assert dedupe.dedupe([{"a": 1, "b": "X"}, {"a": 1, "b": " x"}, {"a": 2, "b": "x"}], ["a", "b"]) == [
        {"a": 1, "b": "X"}, {"a": 2, "b": "x"}]
    assert dedupe.dedupe([], ["id"]) == []


def test_part2_no_mutation_and_validation():
    recs = [{"n": " A "}, {"n": "a"}]
    snapshot = [dict(r) for r in recs]
    dedupe.dedupe(recs, ["n"], keep="last")
    assert recs == snapshot and len(recs) == 2
    with pytest.raises(ValueError):
        dedupe.dedupe(recs, [])
    with pytest.raises(ValueError):
        dedupe.dedupe(recs, ["n"], keep="middle")


# ---- part 3: validate
S = {
    "name": {"type": "str", "required": True, "min": 2, "max": 5},
    "age": {"type": "int", "min": 0, "max": 120},
    "score": {"type": "float", "max": 10},
    "tags": {"type": "list", "max": 2},
    "ok": {"type": "bool"},
    "role": {"choices": ["a", "b"]},
}


@pytest.mark.parametrize("rec,want", [
    ({"name": "Bob", "age": 30, "score": 9, "tags": ["x"], "ok": True, "role": "a"}, []),
    ({}, ["name: missing"]),
    ({"name": None}, ["name: missing"]),
    ({"name": "B"}, ["name: below min 2"]),
    ({"name": "Bobbyx"}, ["name: above max 5"]),
    ({"name": 7}, ["name: expected str"]),
    ({"name": "Bob", "age": True}, ["age: expected int"]),
    ({"name": "Bob", "age": "5"}, ["age: expected int"]),
    ({"name": "Bob", "age": 1.5}, ["age: expected int"]),
    ({"name": "Bob", "age": -1}, ["age: below min 0"]),
    ({"name": "Bob", "age": 121}, ["age: above max 120"]),
    ({"name": "Bob", "age": 0}, []),
    ({"name": "Bob", "score": 11}, ["score: above max 10"]),
    ({"name": "Bob", "score": 10.0}, []),
    ({"name": "Bob", "score": True}, ["score: expected float"]),
    ({"name": "Bob", "score": "x"}, ["score: expected float"]),
    ({"name": "Bob", "tags": ["a", "b", "c"]}, ["tags: above max 2"]),
    ({"name": "Bob", "tags": "ab"}, ["tags: expected list"]),
    ({"name": "Bob", "ok": 1}, ["ok: expected bool"]),
    ({"name": "Bob", "role": "c"}, ["role: not in choices"]),
    ({"name": "Bob", "role": None}, []),
    ({"name": "Bob", "zeta": 1, "alpha": 2}, ["alpha: unknown field", "zeta: unknown field"]),
    ({"age": -1, "name": "B"}, ["name: below min 2", "age: below min 0"]),
    ({"age": 200, "zz": 1}, ["name: missing", "age: above max 120", "zz: unknown field"]),
])
def test_part3_validate(rec, want):
    assert validate.validate(rec, S) == want


def test_part3_rule_details():
    rule = {"x": {"type": "int", "min": 5, "max": 3, "choices": [1]}}
    assert validate.validate({"x": 4}, rule) == ["x: below min 5", "x: above max 3", "x: not in choices"]
    assert validate.validate({"f": True}, {"f": {"type": "bool", "min": 5}}) == []
    assert validate.validate({"s": "abc"}, {"s": {"max": 2}}) == ["s: above max 2"]
    assert validate.validate({"p": 0.25}, {"p": {"type": "float", "min": 0.5}}) == ["p: below min 0.5"]
    assert validate.validate({}, {"a": {"type": "int"}, "b": {}}) == []
    assert validate.validate({"a": None}, {"a": {"required": True}}) == ["a: missing"]
    assert validate.validate({"a": 0}, {"a": {"required": True, "type": "int"}}) == []
    assert validate.validate({"a": ""}, {"a": {"required": True, "type": "str", "min": 1}}) == ["a: below min 1"]
    with pytest.raises(ValueError):
        validate.validate({"x": 1}, {"x": {"type": "date"}})


def test_part3_no_mutation():
    rec = {"name": "B", "extra": 1}
    validate.validate(rec, S)
    assert rec == {"name": "B", "extra": 1}


# ---- part 4: natural sort
@pytest.mark.parametrize("s,want", [
    ("a10b", ("a", 10, "b")), ("7", ("", 7, "")), ("ab", ("ab",)), ("", ("",)), ("A1B22", ("a", 1, "b", 22, "")),
    ("007", ("", 7, "")), ("x²", ("x²",)), ("1²2", ("", 1, "²", 2, "")),
    ("a٣", ("a٣",)), ("Straße", ("strasse",)),
])
def test_part4_key(s, want):
    assert sortkeys.natural_key(s) == want


def test_part4_sorted_basic_and_ties():
    assert sortkeys.natural_sorted(["item10", "item2", "Item1", "item01"]) == ["Item1", "item01", "item2", "item10"]
    assert sortkeys.natural_sorted(["a01", "a1", "A1"]) == ["A1", "a01", "a1"]
    assert sortkeys.natural_sorted(["a1", "a", "1", "b", "10", "9"]) == ["1", "9", "10", "a", "a1", "b"]
    assert sortkeys.natural_sorted(["b", "A", "a", "B"]) == ["A", "a", "B", "b"]
    assert sortkeys.natural_sorted(["file9.txt", "file10.txt", "File1.txt"]) == ["File1.txt", "file9.txt", "file10.txt"]


def test_part4_unicode_digits_are_text():
    assert sortkeys.natural_sorted(["a²", "a1", "1²2"]) == ["1²2", "a1", "a²"]
    assert sortkeys.natural_sorted(["a٣", "a2"]) == ["a2", "a٣"]


def test_part4_key_and_reverse():
    recs = [{"n": "b10"}, {"n": "b2"}, {"n": "B1"}]
    assert [r["n"] for r in sortkeys.natural_sorted(recs, key=lambda d: d["n"])] == ["B1", "b2", "b10"]
    assert sortkeys.natural_sorted(["a1", "A1", "a01", "a2"], reverse=True) == ["a2", "a1", "a01", "A1"]
    src = ["z", "y"]
    assert sortkeys.natural_sorted(src) == ["y", "z"] and src == ["z", "y"]
    assert sortkeys.natural_sorted([]) == []


# ---- part 5: batcher
def test_part5_basic_limits():
    b = batcher.batches
    assert list(b(["a", "b", "c"], 2, 100)) == [["a", "b"], ["c"]]
    assert list(b(["a", "b", "c"], 10, 4)) == [["a", "b"], ["c"]]
    assert list(b(["a", "b", "c"], 10, 6)) == [["a", "b", "c"]]
    assert list(b([], 3, 10)) == []
    assert list(b(["abc"], 1, 4)) == [["abc"]]
    assert list(b(["é", "日"], 5, 7)) == [["é", "日"]]
    assert list(b(["é", "é", "é"], 5, 7)) == [["é", "é"], ["é"]]
    assert list(b(iter(["", "", ""]), 5, 1)) == [[""], [""], [""]]


def test_part5_oversize_item():
    it = batcher.batches(["aa", "bb", "zzzzzzzz"], 1, 5)
    assert next(it) == ["aa"]
    with pytest.raises(ValueError):
        next(it)
    with pytest.raises(ValueError):
        list(batcher.batches(["abcd"], 5, 4))
    assert list(batcher.batches(["abc"], 5, 4)) == [["abc"]]


def test_part5_eager_validation():
    for args in ((0, 10), (-1, 10), (5, 0), (5, -3)):
        with pytest.raises(ValueError):
            batcher.batches(["x"], *args)           # raised at call time, not on iteration


def test_part5_lazy_and_endless():
    consumed = []

    def gen():
        for i in itertools.count():
            consumed.append(i)
            yield str(i)

    it = batcher.batches(gen(), 3, 1000)
    assert next(it) == ["0", "1", "2"]
    assert len(consumed) in (3, 4)
    assert next(it) == ["3", "4", "5"]
    assert len(consumed) < 8
    assert [len(x) for x in itertools.islice(batcher.batches(gen(), 2, 1000), 3)] == [2, 2, 2]


def test_part5_greedy_property():
    items = ["x" * (1 + (i * 7) % 11) for i in range(60)]
    out = list(batcher.batches(items, 4, 20))
    assert [x for b in out for x in b] == items
    cost = lambda b: sum(len(x) + 1 for x in b)
    assert all(0 < len(b) <= 4 and cost(b) <= 20 for b in out)
    for prev, nxt in zip(out, out[1:]):
        assert len(prev) == 4 or cost(prev) + len(nxt[0]) + 1 > 20


# ---- integration (all five parts)
def test_integration():
    recs = [
        {"id": "A10", "tags": ["t%d" % i for i in range(12)], "n": {"v": 1}},
        {"id": " a10 ", "tags": ["x"], "n": {"v": 2}},
        {"id": "A2", "tags": ["y", "z"], "n": {"v": 3}},
    ]
    kept = dedupe.dedupe(recs, ["id"])
    assert kept == [recs[0], recs[2]]
    flat = flatten.flatten(kept[0])
    keys = sortkeys.natural_sorted(flat)
    assert keys[:4] == ["id", "n.v", "tags[0]", "tags[1]"] and keys[-3:] == ["tags[9]", "tags[10]", "tags[11]"]
    assert flatten.unflatten({k: flat[k] for k in keys}) == kept[0]
    lines = [f"{k}={flat[k]}" for k in keys]
    out = list(batcher.batches(lines, 6, 60))
    assert [x for b in out for x in b] == lines
    assert all(sum(len(x) + 1 for x in b) <= 60 and len(b) <= 6 for b in out)
    errs = validate.validate(flatten.flatten(kept[1]), {"id": {"type": "str", "choices": ["A2"]}, "n.v": {"type": "int", "max": 2}})
    assert errs == ["n.v: above max 2", "tags[0]: unknown field", "tags[1]: unknown field"]
    assert len(out) == 3
