import pytest
from listutil import chunk

def test_basic():
    assert chunk([1, 2, 3, 4, 5], 2) == [[1, 2], [3, 4], [5]]
    assert chunk([1, 2, 3, 4], 2) == [[1, 2], [3, 4]]
    assert chunk([1, 2], 5) == [[1, 2]]

def test_empty():
    assert chunk([], 3) == []

def test_bad_size():
    for s in (0, -1):
        with pytest.raises(ValueError):
            chunk([1], s)
