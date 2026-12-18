import pytest
from fmt import humanize
from quota import Quota
from report import usage_report
from units import parse_size


@pytest.mark.parametrize("text,want", [
    ("0", 0), ("8.2MB", 8_200_000), ("8.2 GB", 8_200_000_000), ("1.005kB", 1005),
    ("2.5B", 3), ("1.5", 2), ("0.0005kB", 1), ("0.0004kB", 0), ("1.5KiB", 1536),
    ("0.1GiB", 107374182), ("3 TiB", 3 * 1024**4), ("12", 12), ("1.0MB", 1_000_000),
    ("0.00049kB", 0), ("0.5B", 1),
])
def test_parse_ok(text, want):
    assert parse_size(text) == want


@pytest.mark.parametrize("text", ["", " 1kB", "1kB ", "1  kB", "kB", "1 kb", "1KB", "-1kB",
                                  "1e3", "1.kB", ".5kB", "1,5kB", "1 PB", "+1"])
def test_parse_bad(text):
    with pytest.raises(ValueError):
        parse_size(text)


@pytest.mark.parametrize("n,binary,want", [
    (0, False, "0 B"), (999, False, "999 B"), (1000, False, "1.0 kB"),
    (1250, False, "1.3 kB"), (1249, False, "1.2 kB"), (1350, False, "1.4 kB"),
    (999_949, False, "999.9 kB"), (999_950, False, "1.0 MB"), (999_999, False, "1.0 MB"),
    (999_950_000, False, "1.0 GB"), (1_500_000_000, False, "1.5 GB"),
    (1023, True, "1023 B"), (1024, True, "1.0 KiB"), (1024 * 1023 + 512, True, "1023.5 KiB"),
    (1024 * 1024 - 1, True, "1.0 MiB"), (1024 * 1024 - 52, True, "1023.9 KiB"),
    (1024 * 1024 - 51, True, "1.0 MiB"),
    (1500 * 1000**4, False, "1.5 PB".replace("PB", "TB").replace("1.5", "1500.0")),
    (5 * 1024**5, True, "5120.0 TiB"),
])
def test_humanize(n, binary, want):
    assert humanize(n, binary=binary) == want


def test_humanize_negative():
    with pytest.raises(ValueError):
        humanize(-1)


def test_status_boundaries():
    q = Quota(1000)
    assert q.status() == "ok"
    q.add(799)
    assert q.status() == "ok"
    q.add(1)
    assert q.status() == "warn"       # exactly 80%
    q.add(200)
    assert q.status() == "warn"       # exactly 100%
    q.add(1)
    assert q.status() == "exceeded"


def test_status_exact_with_awkward_limits():
    q = Quota(3)
    q.add(2)   # 66%
    assert q.status() == "ok"
    q = Quota(10**18 + 1)
    q.add(10**18)
    assert q.status() == "warn"
    q.add(2)
    assert q.status() == "exceeded"
    q = Quota(5)
    q.add(4)
    assert q.status() == "warn"


def test_quota_validation_and_string_amounts():
    with pytest.raises(ValueError):
        Quota(0)
    with pytest.raises(ValueError):
        Quota("0kB")
    q = Quota("8.2MB")
    assert q.limit == 8_200_000
    q.add("1.5 MiB")
    q.add(10)
    assert q.used == 1_572_864 + 10
    with pytest.raises(ValueError):
        q.add(-1)


def test_report_pct_floors_and_sorted():
    a = Quota("1MB")
    a.add(996_000)
    b = Quota(1000)
    b.add(1999)
    c = Quota("1KiB")
    assert usage_report({"b": b, "a": a, "c": c}) == [
        "a: 996.0 kB of 1.0 MB (99%)",
        "b: 2.0 kB of 1.0 kB (199%)",
        "c: 0 B of 1.0 kB (0%)",
    ]
