import pytest
from fmt import humanize
from quota import Quota
from report import usage_report
from units import parse_size


def test_parse():
    assert parse_size("10") == 10
    assert parse_size("2 kB") == 2000
    assert parse_size("1KiB") == 1024
    with pytest.raises(ValueError):
        parse_size("1 kb")


def test_humanize():
    assert humanize(512) == "512 B"
    assert humanize(1500000) == "1.5 MB"
    assert humanize(2048, binary=True) == "2.0 KiB"


def test_status_and_report():
    q = Quota("1MB")
    q.add("500kB")
    assert q.status() == "ok"
    assert usage_report({"a": q}) == ["a: 500.0 kB of 1.0 MB (50%)"]
