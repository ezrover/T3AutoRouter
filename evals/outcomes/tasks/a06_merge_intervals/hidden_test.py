import pytest
from intervals import merge_intervals

def test_example():
    assert merge_intervals([(5, 6), (1, 3), (2, 4)]) == [(1, 4), (5, 6)]

def test_touching():
    assert merge_intervals([(1, 3), (3, 5)]) == [(1, 5)]

def test_contained():
    assert merge_intervals([(1, 10), (2, 3), (4, 5)]) == [(1, 10)]

def test_lists_become_tuples():
    r = merge_intervals([[1, 2], [4, 5]])
    assert r == [(1, 2), (4, 5)] and all(isinstance(x, tuple) for x in r)

def test_empty_and_generator():
    assert merge_intervals([]) == []
    assert merge_intervals(iter([(2, 3), (1, 2)])) == [(1, 3)]

def test_point_intervals():
    assert merge_intervals([(2, 2), (2, 2), (3, 3)]) == [(2, 2), (3, 3)]

def test_floats_and_negative():
    assert merge_intervals([(-5, -1), (-2, 0.5), (0.5, 1)]) == [(-5, 1)]

def test_bad_pair():
    with pytest.raises(ValueError):
        merge_intervals([(3, 1)])

def test_input_not_modified():
    data = [[5, 6], [1, 3], [2, 4]]
    merge_intervals(data)
    assert data == [[5, 6], [1, 3], [2, 4]]

def test_chain_after_sort_by_end():
    assert merge_intervals([(1, 4), (2, 3), (3, 9), (10, 11)]) == [(1, 9), (10, 11)]
