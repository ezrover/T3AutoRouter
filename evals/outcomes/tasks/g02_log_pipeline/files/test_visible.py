import logparse
import redact
import topk
import window


def test_parse():
    assert logparse.parse_line("1970-01-01 00:01:00 info hi") == (60, "INFO", "hi")


def test_window():
    assert window.tumbling([0, 1, 12], 10) == [(0, 2), (10, 1)]


def test_redact():
    assert redact.redact("password=abc") == "password=***"


def test_topk():
    assert topk.top_words(["y x x"], 1) == [("x", 2)]
