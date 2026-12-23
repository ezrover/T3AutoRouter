import cronfield
import inicfg
import money
import wrap


def test_money():
    assert money.parse_money("$1,234.50") == 123450
    assert money.format_money(-5) == "-$0.05"


def test_cron():
    assert cronfield.parse_field("1-3,10", 0, 59) == [1, 2, 3, 10]


def test_wrap():
    assert wrap.wrap("aa bb cc", 5) == ["aa bb", "cc"]


def test_ini():
    assert inicfg.parse("[a]\nx = 1\n") == {"a.x": "1"}
