import pytest

import csvio
import pricing
import reorder
import sku


# ---- part 1: sku
@pytest.mark.parametrize("prefix,number,want", [
    ("AB", 1, "AB-000001-8"), ("ABC", 123456, "ABC-123456-6"), ("WXYZ", 0, "WXYZ-000000-0"),
    ("AB", 123, "AB-000123-0"), ("QQ", 999999, None),
])
def test_part1_make(prefix, number, want):
    got = sku.make_sku(prefix, number)
    if want is not None:
        assert got == want
    assert sku.valid_sku(got)


def test_part1_known_luhn_payload():
    # 739871 right-to-left: 1*2=2, 7, 8*2=16->7, 9, 3*2=6, 7 -> 2+7+7+9+6+7 = 38 -> check 2
    assert sku.make_sku("XY", 739871) == "XY-739871-2"


@pytest.mark.parametrize("prefix,number", [
    ("A", 1), ("ABCDE", 1), ("ab", 1), ("A1", 1), ("", 1), ("AB", -1), ("AB", 1000000), ("AB", 1.0),
    ("AB", True), ("AB", "12"), (None, 1), ("ÄB", 1),
])
def test_part1_make_rejects(prefix, number):
    with pytest.raises(ValueError):
        sku.make_sku(prefix, number)


@pytest.mark.parametrize("s,ok", [
    ("AB-000001-8", True), ("AB-000001-9", False), ("ab-000001-8", False), ("AB-00001-8", False),
    ("AB-0000001-8", False), (" AB-000001-8", False), ("AB-000001-8\n", False), ("AB000001-8", False),
    ("ABCDE-000001-8", False), ("AB-000001-88", False), ("AB-٠٠٠٠٠١-8", False),
    ("", False), (None, False), (123, False), ("A-000001-8", False), ("ABC-123456-6", True),
])
def test_part1_valid(s, ok):
    assert sku.valid_sku(s) is ok


def test_part1_parse():
    assert sku.parse_sku("ABC-123456-6") == ("ABC", 123456)
    assert sku.parse_sku("AB-000001-8") == ("AB", 1)
    with pytest.raises(ValueError):
        sku.parse_sku("ABC-123456-7")
    for n in (0, 7, 4242, 999999):
        assert sku.parse_sku(sku.make_sku("ZZ", n)) == ("ZZ", n)


# ---- part 2: pricing
T = [(1, 100), (10, 80), (100, 50)]


@pytest.mark.parametrize("qty,want", [(1, 100), (9, 100), (10, 80), (11, 80), (99, 80), (100, 50), (5000, 50)])
def test_part2_unit_price(qty, want):
    assert pricing.unit_price(T, qty) == want


def test_part2_unit_price_rejects():
    for q in (0, -3):
        with pytest.raises(ValueError):
            pricing.unit_price(T, q)


@pytest.mark.parametrize("qty,pct,want", [
    (10, 0, 800), (9, 0, 900), (1, 50, 50), (1, 1, 99), (5, 10, 450), (10, 100, 0),
    (3, 50, 150), (1, 25, 75),
])
def test_part2_line_total_basic(qty, pct, want):
    assert pricing.line_total(T, qty, pct) == want


def test_part2_half_up_rounding():
    t = [(1, 25)]
    assert pricing.line_total(t, 1, 50) == 12          # discount 12.5 -> 13, total 25-13
    assert pricing.line_total([(1, 1)], 1, 50) == 0    # discount 0.5 -> 1
    assert pricing.line_total([(1, 3)], 1, 50) == 1    # discount 1.5 -> 2
    assert pricing.line_total([(1, 5)], 1, 10) == 4    # discount 0.5 -> 1
    assert pricing.line_total([(1, 1)], 3, 50) == 1    # total 3, discount 1.5 -> 2


@pytest.mark.parametrize("pct", [-1, 101, 5.5, "5"])
def test_part2_discount_rejects(pct):
    with pytest.raises(ValueError):
        pricing.line_total(T, 1, pct)


def test_part2_best_qty():
    t = [(1, 100), (10, 50)]
    assert pricing.best_qty(t, 600) == 12
    assert pricing.best_qty(t, 99) == 0
    assert pricing.best_qty(t, 100) == 1
    assert pricing.best_qty(t, 900) == 18            # 18*50=900; 9*100=900 is smaller
    assert pricing.best_qty(t, 550) == 11
    assert pricing.best_qty(t, 10**9, max_qty=7) == 7
    assert pricing.best_qty(t, 0) == 0
    assert pricing.best_qty([(1, 100), (10, 10)], 150) == 15


# ---- part 3: reorder
def test_part3_reorder_qty():
    assert reorder.reorder_qty(5, [2, 2], 3, 1) == 3
    assert reorder.reorder_qty(0, [1, 2], 2, 1) == 5           # 3/2*3 = 4.5 -> 5
    assert reorder.reorder_qty(100, [1, 2], 2, 1) == 0
    assert reorder.reorder_qty(0, [3], 2, 0, pack=4) == 8      # need 6 -> 8
    assert reorder.reorder_qty(0, [3], 2, 0, pack=6) == 6
    assert reorder.reorder_qty(10, [], 5, 5) == 0
    assert reorder.reorder_qty(0, [0, 0, 0], 5, 5) == 0
    assert reorder.reorder_qty(4, [1] * 7, 3, 2) == 1


def test_part3_exact_arithmetic():
    # 0.1-style float traps: 3 sales of 10 over 3 days, 3 days cover -> exactly 30
    assert reorder.reorder_qty(0, [10, 10, 10], 3, 0) == 30
    big = [10**15 + 1] * 3
    assert reorder.reorder_qty(0, big, 1, 0) == 10**15 + 1
    assert reorder.reorder_qty(0, [1, 1, 1], 7, 0) == 7
    assert reorder.reorder_qty(0, [1, 0, 0], 1, 0) == 1        # ceil(1/3)


@pytest.mark.parametrize("args", [
    (-1, [1], 1, 1), (0, [-1], 1, 1), (0, [1], -1, 1), (0, [1], 1, -1), (0, [1], 1, 1, 0),
])
def test_part3_rejects(args):
    with pytest.raises(ValueError):
        reorder.reorder_qty(*args)


def test_part3_days_of_cover():
    assert reorder.days_of_cover(10, [2, 3]) == 4              # 10*2//5
    assert reorder.days_of_cover(0, [1]) == 0
    assert reorder.days_of_cover(10, []) is None
    assert reorder.days_of_cover(10, [0, 0]) is None
    assert reorder.days_of_cover(7, [1, 1, 1]) == 7
    assert reorder.days_of_cover(5, [3]) == 1
    with pytest.raises(ValueError):
        reorder.days_of_cover(-1, [1])


def test_part3_plan():
    items = [
        {"sku": "B", "on_hand": 0, "daily_sales": [2], "lead_days": 5, "safety_days": 0},
        {"sku": "A", "on_hand": 0, "daily_sales": [2], "lead_days": 5, "safety_days": 0},
        {"sku": "C", "on_hand": 50, "daily_sales": [2], "lead_days": 5, "safety_days": 0},
        {"sku": "D", "on_hand": 0, "daily_sales": [4], "lead_days": 5, "safety_days": 0, "pack": 12},
    ]
    assert reorder.plan(items) == [("D", 24), ("A", 10), ("B", 10)]
    assert reorder.plan([]) == []


# ---- part 4: csv
def test_part4_read_quotes():
    text = 'name,note\n"Smith, Jo","said ""hi"""\nplain,"two\nlines"\n'
    assert csvio.read_rows(text) == [
        {"name": "Smith, Jo", "note": 'said "hi"'},
        {"name": "plain", "note": "two\nlines"},
    ]


def test_part4_read_edge_cases():
    assert csvio.read_rows("﻿a,b\r\n1,2\r\n\r\n3\r\n") == [{"a": "1", "b": "2"}, {"a": "3", "b": ""}]
    assert csvio.read_rows("") == []
    assert csvio.read_rows("a,b\n") == []
    assert csvio.read_rows("a\n\n\n1\n\n2") == [{"a": "1"}, {"a": "2"}]
    assert csvio.read_rows('a,b\n,""\n') == [{"a": "", "b": ""}]
    with pytest.raises(ValueError):
        csvio.read_rows("a,b\n1,2,3\n")
    with pytest.raises(ValueError):
        csvio.read_rows("a,a\n1,2\n")


def test_part4_write():
    rows = [{"id": 1, "name": "Smith, Jo", "note": None}, {"id": 2, "name": 'say "x"', "note": "a\nb"}, {"id": 3}]
    out = csvio.write_rows(rows, ["id", "name", "note"])
    assert out == 'id,name,note\n1,"Smith, Jo",\n2,"say ""x""","a\nb"\n3,,\n'
    assert csvio.write_rows([], ["a", "b"]) == "a,b\n"
    assert csvio.write_rows([{"a": 1.5, "b": True, "zz": "ignored"}], ["b", "a"]) == "b,a\nTrue,1.5\n"


def test_part4_roundtrip():
    rows = [{"a": "x,y", "b": '"q"'}, {"a": "line1\nline2", "b": " lead"}, {"a": "", "b": "end,"}]
    assert csvio.read_rows(csvio.write_rows(rows, ["a", "b"])) == rows


# ---- integration (parts 1, 2, 4)
def test_integration():
    tiers = [(1, 250), (12, 200)]
    text = "sku,qty\r\nAB-000001-8,12\r\nAB-000001-9,5\r\n\"AB-000123-0\",1\r\n"
    out = []
    for r in csvio.read_rows(text):
        if sku.valid_sku(r["sku"]):
            out.append({"sku": r["sku"], "total": pricing.line_total(tiers, int(r["qty"]), 10)})
    assert csvio.write_rows(out, ["sku", "total"]) == "sku,total\nAB-000001-8,2160\nAB-000123-0,225\n"
