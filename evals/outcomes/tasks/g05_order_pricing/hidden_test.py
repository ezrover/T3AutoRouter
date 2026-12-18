import pytest

import allocation
import coupons
import invoice_text
import shipping
import tax


# ---- part 1: tax
@pytest.mark.parametrize("net,bp,want", [
    (1050, 825, 87), (1000, 1000, 100), (5, 1000, 1), (4, 1000, 0), (-5, 1000, -1), (-4, 1000, 0),
    (0, 500, 0), (1, 0, 0), (199, 825, 16), (10000, 2000, 2000), (333, 3333, 111), (10**12, 825, 82500000000),
])
def test_part1_tax_on_net(net, bp, want):
    assert tax.tax_on_net(net, bp) == want


@pytest.mark.parametrize("gross,bp,want", [
    (1087, 825, (1004, 83)), (100, 2000, (83, 17)), (0, 500, (0, 0)), (-1087, 825, (-1004, -83)),
    (105, 500, (100, 5)), (1, 2000, (1, 0)), (6, 2000, (5, 1)), (7, 2000, (6, 1)), (3, 1000, (3, 0)),
    (3, 10000, (2, 1)), (-3, 10000, (-2, -1)), (500, 0, (500, 0)),
])
def test_part1_split_gross(gross, bp, want):
    assert tax.split_gross(gross, bp) == want


def test_part1_split_adds_up():
    for g in range(-300, 3000, 37):
        for bp in (0, 500, 825, 2000):
            n, t = tax.split_gross(g, bp)
            assert n + t == g


@pytest.mark.parametrize("args", [(100, -1), (100.0, 500), (100, 5.0), (True, 500), (100, True), ("100", 500)])
def test_part1_rejects(args):
    with pytest.raises(ValueError):
        tax.tax_on_net(*args)
    with pytest.raises(ValueError):
        tax.split_gross(*args)


# ---- part 2: allocation
@pytest.mark.parametrize("total,weights,want", [
    (100, [1, 1, 1], [34, 33, 33]), (5, [1, 1], [3, 2]), (10, [1, 2, 3], [2, 3, 5]), (0, [1, 2], [0, 0]),
    (-100, [1, 1, 1], [-34, -33, -33]), (7, [0, 1, 0], [0, 7, 0]), (1, [1, 1, 1], [1, 0, 0]),
    (2, [5, 5, 5], [1, 1, 0]), (100, [1, 2], [33, 67]), (10, [3, 3, 4], [3, 3, 4]),
    (1000000007, [1, 1], [500000004, 500000003]),
    (10**18, [1, 1, 1], [333333333333333334, 333333333333333333, 333333333333333333]),
    (3, [1, 0, 1, 0, 1], [1, 0, 1, 0, 1]), (2, [0, 1, 1, 0], [0, 1, 1, 0]),
    (5, [2, 1, 1], [3, 1, 1]), (1, [0, 3, 3], [0, 1, 0]), (-1, [1, 1], [-1, 0]),
])
def test_part2_allocate(total, weights, want):
    assert allocation.allocate(total, weights) == want


def test_part2_remainder_goes_to_largest_not_last():
    assert allocation.allocate(10, [7, 1, 1, 1]) == [7, 1, 1, 1]
    assert allocation.allocate(11, [1, 6, 1, 3]) == [1, 6, 1, 3]
    assert allocation.allocate(3, [1, 3, 2]) == [1, 1, 1]      # tie on remainder: lower index first
    assert allocation.allocate(3, [2, 3, 1]) == [1, 2, 0]


def test_part2_invariants():
    for total in (0, 1, 99, 1001, -77):
        for w in ([1], [3, 1, 4, 1, 5], [0, 9, 0, 1], [100, 1]):
            got = allocation.allocate(total, w)
            assert sum(got) == total and len(got) == len(w)
            assert all(g == 0 for g, x in zip(got, w) if x == 0)
            for g, x in zip(got, w):
                assert abs(g * sum(w) - total * x) < sum(w)


@pytest.mark.parametrize("weights", [[], [0, 0], [-1, 2], [-3, 3]])
def test_part2_rejects(weights):
    with pytest.raises(ValueError):
        allocation.allocate(10, weights)


# ---- part 3: shipping
@pytest.mark.parametrize("w,zone,want", [
    (100, "local", 450), (500, "local", 450), (501, "local", 800), (501, "national", 960),
    (100, "remote", 610), (2000, "remote", 1080), (2001, "remote", 2025), (30000, "remote", 4725),
    (30000, "intl", 8750), (100, "intl", 1125), (100, "national", 540), (10000, "national", 1800),
    (10001, "intl", 8750), (1, "local", 450), (2000, "local", 800), (5000, "national", 1800),
])
def test_part3_cost(w, zone, want):
    assert shipping.shipping_cost(w, zone) == want


def test_part3_free_local():
    assert shipping.shipping_cost(100, "local", 5000) == 0
    assert shipping.shipping_cost(100, "local", 4999) == 450
    assert shipping.shipping_cost(100, "national", 99999) == 540
    assert shipping.shipping_cost(30000, "local", order_cents=7000) == 0


@pytest.mark.parametrize("args", [
    (0, "local"), (-1, "local"), (30001, "local"), (1.5, "local"), (True, "local"), ("5", "local"),
    (100, "mars"), (100, "Local"), (0, "local", 9999), (100, "mars", 9999),
])
def test_part3_rejects(args):
    with pytest.raises(ValueError):
        shipping.shipping_cost(*args)


# ---- part 4: coupons
def c(code, kind, value, **kw):
    return {"code": code, "kind": kind, "value": value, **kw}


def test_part4_order_percent_then_fixed():
    assert coupons.apply_coupons(1000, [c("A", "fixed", 100), c("B", "percent", 10)]) == (
        800, [("B", 100), ("A", 100)])
    assert coupons.apply_coupons(1000, [c("T1", "percent", 10), c("T2", "percent", 10)]) == (
        810, [("T1", 100), ("T2", 90)])


def test_part4_rounding_cap_floor():
    assert coupons.apply_coupons(25, [c("P", "percent", 10)]) == (22, [("P", 3)])          # 2.5 -> 3
    assert coupons.apply_coupons(35, [c("P", "percent", 10)]) == (31, [("P", 4)])          # 3.5 -> 4
    assert coupons.apply_coupons(5000, [c("H", "percent", 50, max_discount=1000)]) == (4000, [("H", 1000)])
    assert coupons.apply_coupons(500, [c("F1", "fixed", 300), c("F2", "fixed", 300)]) == (
        0, [("F1", 300), ("F2", 200)])
    assert coupons.apply_coupons(100, [c("X", "fixed", 500)]) == (0, [("X", 100)])
    assert coupons.apply_coupons(1000, [c("Z", "fixed", 500, max_discount=100)]) == (500, [("Z", 500)])
    assert coupons.apply_coupons(1000, [c("ALL", "percent", 100), c("F", "fixed", 5)]) == (0, [("ALL", 1000)])
    assert coupons.apply_coupons(0, [c("Z", "percent", 10), c("F", "fixed", 5)]) == (0, [])
    assert coupons.apply_coupons(1000, []) == (1000, [])


def test_part4_duplicates():
    got = coupons.apply_coupons(1000, [c("Save", "fixed", 100), c("SAVE", "fixed", 100), c("save", "percent", 50)])
    assert got == (900, [("Save", 100)])
    got = coupons.apply_coupons(1000, [c("A", "percent", 10), c("a", "fixed", 100), c("B", "fixed", 50)])
    assert got == (850, [("A", 100), ("B", 50)])


def test_part4_rejects():
    with pytest.raises(ValueError):
        coupons.apply_coupons(100, [c("A", "bogus", 5)])
    with pytest.raises(ValueError):
        coupons.apply_coupons(100, [c("A", "fixed", -5)])
    with pytest.raises(ValueError):
        coupons.apply_coupons(100, [c("A", "percent", -1)])


# ---- part 5: invoice text
LINES = [("Widget", 2, 1250), ("A very long description that is cut", 1, -100), ("Gold plated thing", 3, 123456)]


def test_part5_default_layout_unchanged():
    assert invoice_text.render_invoice(LINES) == (
        "Widget                     2 x   $12.50 =    $25.00\n"
        "A very long description    1 x   -$1.00 =    -$1.00\n"
        "Gold plated thing          3 x $1234.56 =  $3703.68\n"
        "---------------------------------------------------\n"
        "TOTAL                                      $3727.68\n"
    )
    assert invoice_text.render_invoice(LINES) == invoice_text.render_invoice(LINES, width=51, currency="$")
    assert invoice_text.fmt_cents(1250) == "$12.50" and invoice_text.fmt_cents(-5) == "-$0.05"


def test_part5_width_and_currency():
    assert invoice_text.render_invoice(LINES, width=40, currency="EUR ") == (
        "Widget          2 x EUR 12.50 = EUR 25.00\n"
        "A very long d   1 x -EUR 1.00 = -EUR 1.00\n"
        "Gold plated t   3 x EUR 1234.56 = EUR 3703.68\n"
        "----------------------------------------\n"
        "TOTAL                          EUR 3727.68\n"
    )
    wide = invoice_text.render_invoice([("Widget", 1, 100)], width=60)
    assert wide.splitlines()[0] == "Widget" + " " * 27 + "   1 x    $1.00 =     $1.00"
    assert wide.splitlines()[1] == "-" * 60
    assert wide.splitlines()[2] == "TOTAL" + " " * 46 + "    $1.00"


def test_part5_edges():
    assert invoice_text.render_invoice([], width=35) == "-" * 35 + "\n" + "TOTAL" + " " * 21 + "    $0.00\n"
    assert invoice_text.render_invoice([], width=35, currency="") .endswith("     0.00\n")
    with pytest.raises(ValueError):
        invoice_text.render_invoice([], width=34)


# ---- integration (all five parts)
def test_integration():
    lines = [1999, 2501]
    subtotal = sum(lines)
    final, applied = coupons.apply_coupons(subtotal, [c("TEN", "percent", 10)])
    assert (final, applied) == (4050, [("TEN", 450)])
    shares = allocation.allocate(applied[0][1], lines)
    assert shares == [200, 250]
    discounted = [a - b for a, b in zip(lines, shares)]
    assert sum(discounted) == final
    splits = [tax.split_gross(d, 825) for d in discounted]
    assert splits == [(1662, 137), (2079, 172)]
    net, vat = sum(s[0] for s in splits), sum(s[1] for s in splits)
    assert (net, vat) == (3741, 309)
    ship = shipping.shipping_cost(900, "national", final)
    assert ship == 960
    out = invoice_text.render_invoice([("Goods (net)", 1, net), ("VAT", 1, vat), ("Shipping", 1, ship)],
                                      width=40, currency="GBP ")
    rows = out.splitlines()
    assert len(rows) == 5 and rows[0].startswith("Goods (net)")
    assert rows[-1] == "TOTAL" + " " * 26 + "GBP 50.10"
    assert tax.tax_on_net(net, 825) == 309
