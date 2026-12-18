import pytest
from intervals import merge, gaps

def test_merge_basic():
    assert merge([(5, 8), (1, 3), (2, 4)]) == [(1, 8)]
    assert merge([(1, 3), (4, 6)]) == [(1, 6)]
    assert merge([(1, 3), (5, 6)]) == [(1, 3), (5, 6)]
    assert merge([]) == []

def test_merge_contained_and_touch():
    assert merge([(1, 10), (2, 3), (4, 5)]) == [(1, 10)]
    assert merge([(3, 3), (3, 3)]) == [(3, 3)]
    assert merge([(-5, -1), (0, 2)]) == [(-5, 2)]

def test_merge_no_mutation_and_type():
    src = [(4, 6), (1, 3)]
    out = merge(src)
    assert src == [(4, 6), (1, 3)]
    assert out == [(1, 6)] and all(isinstance(t, tuple) for t in out)

def test_merge_bad():
    with pytest.raises(ValueError):
        merge([(3, 1)])

def test_gaps():
    assert gaps([(2, 4), (8, 9)], 0, 10) == [(0, 1), (5, 7), (10, 10)]
    assert gaps([(0, 10)], 0, 10) == []
    assert gaps([], 3, 7) == [(3, 7)]
    assert gaps([(-5, 2), (9, 20)], 0, 10) == [(3, 8)]
    assert gaps([(20, 30)], 0, 10) == [(0, 10)]
    assert gaps([(5, 6), (1, 2), (3, 4)], 1, 6) == []
    assert gaps([(1, 1)], 1, 1) == []
    assert gaps([(0, 0)], 1, 1) == [(1, 1)]

def test_gaps_bad():
    with pytest.raises(ValueError):
        gaps([], 5, 4)
