from pager import paginate, page_count

DATA = list(range(23))

def test_first_page():
    assert paginate(DATA, 1, 10) == list(range(10))

def test_last_partial_page():
    assert paginate(DATA, 3, 10) == [20, 21, 22]

def test_past_end_empty():
    assert paginate(DATA, 4, 10) == []

def test_counts():
    assert page_count(23, 10) == 3
    assert page_count(20, 10) == 2
    assert page_count(0, 10) == 0
    assert page_count(1, 10) == 1
