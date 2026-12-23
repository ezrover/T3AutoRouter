import pytest
from batching import chunk

def test_partial_last():
    assert chunk([1, 2, 3, 4, 5], 2) == [[1, 2], [3, 4], [5]]

def test_exact():
    assert chunk([1, 2, 3, 4], 2) == [[1, 2], [3, 4]]

def test_size_larger_than_list():
    assert chunk([1, 2], 5) == [[1, 2]]

def test_empty():
    assert chunk([], 3) == []

def test_size_one():
    assert chunk("abc", 1) == ["a", "b", "c"]

def test_bad_size():
    with pytest.raises(ValueError):
        chunk([1], 0)
