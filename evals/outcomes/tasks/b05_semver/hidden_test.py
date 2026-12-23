import pytest
from semver import compare, sort_versions

def test_spec_order():
    order = ["1.0.0-alpha", "1.0.0-alpha.1", "1.0.0-alpha.beta", "1.0.0-beta", "1.0.0-beta.2",
             "1.0.0-beta.11", "1.0.0-rc.1", "1.0.0", "1.0.1", "1.1.0", "2.0.0"]
    import random
    r = random.Random(3)
    sh = order[:]
    r.shuffle(sh)
    assert sort_versions(sh) == order

def test_numeric_not_lexical():
    assert compare("1.10.0", "1.9.0") == 1
    assert compare("1.0.0-2", "1.0.0-10") == -1
    assert compare("10.0.0", "9.99.99") == 1

def test_numeric_lt_alnum():
    assert compare("1.0.0-1", "1.0.0-a") == -1
    assert compare("1.0.0-a", "1.0.0-1") == 1
    assert compare("1.0.0-Z", "1.0.0-a") == -1
    assert compare("1.0.0-1a", "1.0.0-2") == 1

def test_build_ignored():
    assert compare("1.0.0+a", "1.0.0+b") == 0
    assert compare("1.0.0-rc.1+x", "1.0.0-rc.1") == 0
    assert compare("1.0.0+zzz", "1.0.1") == -1

def test_equal_and_sort_copy():
    assert compare("1.2.3", "1.2.3") == 0
    src = ["2.0.0", "1.0.0"]
    out = sort_versions(src)
    assert out == ["1.0.0", "2.0.0"] and src == ["2.0.0", "1.0.0"]

@pytest.mark.parametrize("bad", ["1.0", "1", "1.0.0.0", "a.b.c", "01.0.0", "1.02.0", "1.0.0-", "1.0.0-01",
                                 "1.0.0-a..b", "", "1.0.0+", "1.0.-1", "1.0.0-a_b", "v1.0.0"])
def test_bad(bad):
    with pytest.raises(ValueError):
        compare(bad, "1.0.0")
    with pytest.raises(ValueError):
        compare("1.0.0", bad)

def test_zero_numeric_ok():
    assert compare("1.0.0-0", "1.0.0-1") == -1
    assert compare("0.0.0", "0.0.1") == -1
