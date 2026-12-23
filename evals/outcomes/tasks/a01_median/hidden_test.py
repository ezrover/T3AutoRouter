import pytest
from stats_util import median

def test_unsorted_odd():
    assert median([5, 1, 3]) == 3

def test_unsorted_even():
    assert median([9, 1, 4, 2]) == 3.0

def test_single_and_sorted():
    assert median([7]) == 7
    assert median([1, 2, 3, 4, 5]) == 3

def test_negative_and_float():
    assert median([2.5, -1, 10]) == 2.5

def test_empty():
    with pytest.raises(ValueError):
        median([])
