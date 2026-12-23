import batcher
import dedupe
import flatten
import sortkeys
import validate


def test_flatten():
    assert flatten.flatten({"a": [1, {"b": 2}]}) == {"a[0]": 1, "a[1].b": 2}


def test_dedupe():
    recs = [{"id": 1}, {"id": 1}, {"id": 2}]
    assert dedupe.dedupe(recs, ["id"]) == [{"id": 1}, {"id": 2}]


def test_validate():
    assert validate.validate({"a": 1}, {"a": {"type": "int"}}) == []


def test_sort():
    assert sortkeys.natural_sorted(["a10", "a2"]) == ["a2", "a10"]


def test_batches():
    assert list(batcher.batches(["a", "b", "c"], 2, 100)) == [["a", "b"], ["c"]]
