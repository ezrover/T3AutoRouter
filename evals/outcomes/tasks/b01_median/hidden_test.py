import pytest
from stats import median

def test_even():
    assert median([4, 1, 3, 2]) == 2.5
    assert median([10, 20]) == 15

def test_odd():
    assert median([3, 1, 2]) == 2
    assert median([7]) == 7

def test_empty():
    with pytest.raises(ValueError):
        median([])

def test_no_mutation():
    v = [3, 1, 2, 4]
    median(v)
    assert v == [3, 1, 2, 4]
