from datetime import date

import pytest

import durations
import icsfold
import recurrence
import slots
import workdays


# ---- part 1: durations
@pytest.mark.parametrize("text,want", [
    ("1h30m", 5400), ("2d 3h", 183600), ("90s", 90), ("0s", 0), ("1w", 604800),
    ("1w2d3h4m5s", 604800 + 172800 + 10800 + 240 + 5), ("1d 2h3m", 86400 + 7380), ("007m", 420),
    ("1000000s", 10**6), ("5m 10s", 310),
])
def test_part1_parse(text, want):
    assert durations.parse_duration(text) == want


@pytest.mark.parametrize("text", [
    "", "5", "1h 30", "3x", "1H", "30m1h", "1h1h", "1h  30m", " 1h", "1h ", "-1h", "+1h", "1.5h",
    "1h,30m", "h", "1 h", "١h", "1m1w", "1s1s", None,
])
def test_part1_parse_rejects(text):
    with pytest.raises(ValueError):
        durations.parse_duration(text)


@pytest.mark.parametrize("sec,want", [
    (0, "0s"), (1, "1s"), (59, "59s"), (60, "1m"), (3599, "59m59s"), (3600, "1h"), (5400, "1h30m"),
    (86400, "1d"), (93784, "1d2h3m4s"), (604800, "1w"), (604801, "1w1s"), (14 * 86400 + 60, "2w1m"),
    (10**7, "16w3d17h46m40s"),
])
def test_part1_format(sec, want):
    assert durations.format_duration(sec) == want


@pytest.mark.parametrize("bad", [-1, 1.5, "60", True, None])
def test_part1_format_rejects(bad):
    with pytest.raises(ValueError):
        durations.format_duration(bad)


def test_part1_roundtrip():
    for s in (0, 1, 61, 3661, 90061, 700000, 123456789):
        assert durations.parse_duration(durations.format_duration(s)) == s


# ---- part 2: recurrence
def test_part2_month_end():
    assert recurrence.monthly(date(2024, 1, 31), 5) == [
        date(2024, 1, 31), date(2024, 2, 29), date(2024, 3, 31), date(2024, 4, 30), date(2024, 5, 31)]
    assert recurrence.monthly(date(2023, 1, 31), 3) == [date(2023, 1, 31), date(2023, 2, 28), date(2023, 3, 31)]
    assert recurrence.monthly(date(2023, 1, 30), 3)[1:] == [date(2023, 2, 28), date(2023, 3, 30)]


def test_part2_month_year_rollover_and_counts():
    out = recurrence.monthly(date(2023, 11, 15), 4)
    assert out == [date(2023, 11, 15), date(2023, 12, 15), date(2024, 1, 15), date(2024, 2, 15)]
    assert recurrence.monthly(date(2023, 12, 31), 2) == [date(2023, 12, 31), date(2024, 1, 31)]
    assert recurrence.monthly(date(2024, 5, 1), 0) == []
    assert recurrence.monthly(date(2024, 5, 1), -2) == []
    assert recurrence.monthly(date(2024, 5, 1), 1) == [date(2024, 5, 1)]
    assert len(recurrence.monthly(date(2020, 12, 31), 30)) == 30
    assert recurrence.monthly(date(2020, 12, 31), 30)[-1] == date(2023, 5, 31)


def test_part2_yearly():
    assert recurrence.yearly(date(2024, 2, 29), 5) == [
        date(2024, 2, 29), date(2025, 2, 28), date(2026, 2, 28), date(2027, 2, 28), date(2028, 2, 29)]
    assert recurrence.yearly(date(2023, 6, 1), 3) == [date(2023, 6, 1), date(2024, 6, 1), date(2025, 6, 1)]
    assert recurrence.yearly(date(2024, 2, 29), 0) == []
    assert recurrence.yearly(date(1999, 12, 31), 2) == [date(1999, 12, 31), date(2000, 12, 31)]


# ---- part 3: workdays
def test_part3_add_forward_back():
    fri = date(2024, 3, 8)
    assert workdays.add_workdays(fri, 1) == date(2024, 3, 11)
    assert workdays.add_workdays(fri, 5) == date(2024, 3, 15)
    assert workdays.add_workdays(fri, 6) == date(2024, 3, 18)
    assert workdays.add_workdays(date(2024, 3, 11), -1) == fri
    assert workdays.add_workdays(date(2024, 3, 11), -6) == date(2024, 3, 1)
    assert workdays.add_workdays(date(2024, 3, 10), 1) == date(2024, 3, 11)     # from Sunday
    assert workdays.add_workdays(date(2024, 3, 10), -1) == fri
    assert workdays.add_workdays(date(2024, 3, 9), 0) == date(2024, 3, 9)       # n == 0 untouched
    assert workdays.add_workdays(date(2024, 1, 1), 260) == date(2024, 12, 30)


def test_part3_holidays():
    hol = {date(2024, 3, 11), date(2024, 3, 12)}
    assert workdays.add_workdays(date(2024, 3, 8), 1, hol) == date(2024, 3, 13)
    assert workdays.add_workdays(date(2024, 3, 13), -1, hol) == date(2024, 3, 8)
    assert workdays.add_workdays(date(2024, 3, 8), 1, [date(2024, 3, 9)]) == date(2024, 3, 11)  # weekend holiday no effect
    assert workdays.is_workday(date(2024, 3, 8)) and not workdays.is_workday(date(2024, 3, 9))
    assert not workdays.is_workday(date(2024, 3, 8), {date(2024, 3, 8)})
    assert workdays.is_workday(date(2024, 3, 8), frozenset())


def test_part3_between():
    assert workdays.workdays_between(date(2024, 3, 4), date(2024, 3, 11)) == 5
    assert workdays.workdays_between(date(2024, 3, 4), date(2024, 3, 5)) == 1
    assert workdays.workdays_between(date(2024, 3, 9), date(2024, 3, 11)) == 0
    assert workdays.workdays_between(date(2024, 3, 4), date(2024, 3, 4)) == 0
    assert workdays.workdays_between(date(2024, 3, 11), date(2024, 3, 4)) == 0
    assert workdays.workdays_between(date(2024, 3, 4), date(2024, 3, 11), {date(2024, 3, 6)}) == 4
    assert workdays.workdays_between(date(2024, 1, 1), date(2025, 1, 1)) == 262
    a = date(2024, 3, 1)
    for n in (1, 7, 30):
        assert workdays.workdays_between(a, workdays.add_workdays(a, n)) == n


# ---- part 4: slots
@pytest.mark.parametrize("busy,ds,de,ml,want", [
    ([], 0, 100, 10, [(0, 100)]),
    ([(60, 120)], 0, 180, 30, [(0, 60), (120, 180)]),
    ([(50, 60), (10, 30)], 0, 100, 10, [(0, 10), (30, 50), (60, 100)]),
    ([(10, 100), (20, 30)], 0, 200, 1, [(0, 10), (100, 200)]),                   # nested: keep the larger end
    ([(10, 40), (30, 60), (50, 70)], 0, 100, 1, [(0, 10), (70, 100)]),
    ([(10, 20), (20, 30)], 0, 40, 1, [(0, 10), (30, 40)]),                         # touching
    ([(-50, 10), (90, 500)], 0, 100, 1, [(10, 90)]),                               # clipped to the day
    ([(200, 300)], 0, 100, 1, [(0, 100)]),                                         # entirely after
    ([(-300, -200)], 0, 100, 1, [(0, 100)]),                                       # entirely before
    ([(0, 100)], 0, 100, 1, []),
    ([(30, 30), (50, 40)], 0, 100, 1, [(0, 100)]),                                 # empty / reversed ignored
    ([(10, 20), (25, 90)], 0, 100, 11, []),
    ([(10, 20), (25, 90)], 0, 100, 5, [(0, 10), (20, 25), (90, 100)]),
    ([(-10, 200)], 0, 100, 1, []),
    ([(40, 50)], 10, 90, 40, [(50, 90)]),
    ([(40, 50)], 10, 90, 41, []),
])
def test_part4_free_slots(busy, ds, de, ml, want):
    assert slots.free_slots(busy, ds, de, ml) == want


def test_part4_edges():
    assert slots.free_slots([(1, 2)], 100, 100, 1) == []
    assert slots.free_slots([], 100, 50, 1) == []
    with pytest.raises(ValueError):
        slots.free_slots([], 0, 10, 0)
    busy = [(30, 40), (10, 20)]
    slots.free_slots(busy, 0, 50, 1)
    assert busy == [(30, 40), (10, 20)]           # input not mutated


# ---- part 5: ics folding
def test_part5_fold_ascii():
    assert icsfold.fold("abcdef", 5) == "abcde\r\n f"
    assert icsfold.fold("abcde", 5) == "abcde"
    assert icsfold.fold("a" * 10, 5) == "aaaaa\r\n aaaa\r\n a"
    assert icsfold.fold("a" * 9, 5) == "aaaaa\r\n aaaa"
    assert icsfold.fold("a" * 10, 6) == "aaaaaa\r\n aaaa"
    assert icsfold.fold("", 5) == ""
    s = "x" * 200
    out = icsfold.fold(s)
    parts = out.split("\r\n")
    assert [len(p) for p in parts] == [75, 75, 52]
    assert all(p.startswith(" ") for p in parts[1:])


def test_part5_fold_multibyte():
    # each "é" is 2 bytes, "日" is 3 bytes, "😀" is 4 bytes
    assert icsfold.fold("ééé", 5) == "éé\r\n é"
    assert icsfold.fold("aéé", 5) == "aéé"   # 5 bytes fits
    assert icsfold.fold("aaéé", 5) == "aaé\r\n é"
    assert icsfold.fold("日日日", 5) == "日\r\n 日\r\n 日"
    assert icsfold.fold("😀😀😀", 5) == "😀\r\n 😀\r\n 😀"
    assert icsfold.fold("ab😀", 5) == "ab\r\n 😀"
    assert icsfold.fold("a日日", 6) == "a日\r\n 日"


def test_part5_fold_rejects():
    with pytest.raises(ValueError):
        icsfold.fold("abc", 4)
    with pytest.raises(ValueError):
        icsfold.fold("a\nb", 10)
    with pytest.raises(ValueError):
        icsfold.fold("a\rb", 10)


def test_part5_unfold():
    assert icsfold.unfold("abc\r\n def\r\n\tghi") == "abcdefghi"
    assert icsfold.unfold("abc\r\n  def") == "abc def"
    assert icsfold.unfold("abc\r\ndef") == "abc\r\ndef"
    assert icsfold.unfold("abc\n def") == "abc\n def"
    assert icsfold.unfold("") == ""


def test_part5_roundtrip():
    for text in ("a" * 300, "日本語のテキスト" * 20, "x😀y" * 40, "ñ" * 77):
        for limit in (5, 8, 75):
            folded = icsfold.fold(text, limit)
            lines = folded.split("\r\n")
            assert len(lines[0].encode()) <= limit
            assert all(len(l.encode()) <= limit for l in lines[1:])
            assert icsfold.unfold(folded) == text


# ---- integration (parts 1, 2, 3, 4, 5)
def test_integration():
    hol = {date(2024, 4, 1)}
    raw = recurrence.monthly(date(2024, 1, 31), 4)
    assert raw == [date(2024, 1, 31), date(2024, 2, 29), date(2024, 3, 31), date(2024, 4, 30)]
    one = date.resolution
    moved = [d if workdays.is_workday(d, hol) else workdays.add_workdays(d - one, 1, hol) for d in raw]
    assert moved == [date(2024, 1, 31), date(2024, 2, 29), date(2024, 4, 2), date(2024, 4, 30)]
    length = durations.parse_duration("1h30m")
    assert length == 5400
    busy = [(600, 600 + length // 60), (660, 720)]
    assert slots.free_slots(busy, 540, 1020, 60) == [(540, 600), (720, 1020)]
    summary = "SUMMARY:" + ", ".join(d.isoformat() for d in moved) + " " + durations.format_duration(length * len(moved))
    assert summary.endswith(" 6h")
    folded = icsfold.fold(summary, 30)
    assert all(len(l.encode()) <= 30 for l in folded.split("\r\n"))
    assert icsfold.unfold(folded) == summary
