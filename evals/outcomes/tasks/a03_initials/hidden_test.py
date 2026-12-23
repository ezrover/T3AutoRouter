from names import initials

def test_basic():
    assert initials("ada lovelace") == "AL"

def test_spaces():
    assert initials("  grace   brewster hopper ") == "GBH"

def test_blank():
    assert initials("") == ""
    assert initials("   ") == ""

def test_already_upper_and_tabs():
    assert initials("Alan\tTuring") == "AT"

def test_single():
    assert initials("plato") == "P"
