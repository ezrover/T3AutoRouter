from datetime import date
import pytest
import catalog, coupons
from catalog import Product
from coupons import Coupon, CouponError
from cart import Cart
from pricing import compute_totals
from checkout import place_order, render_receipt

TODAY = date(2024, 6, 15)

@pytest.fixture(autouse=True)
def setup():
    catalog.clear(); coupons.clear()
    catalog.add_product(Product("tee", "Tee", 2500, "apparel"))
    catalog.add_product(Product("mug", "Mug", 1299, "home"))
    catalog.add_product(Product("gum", "Gum", 25, "candy"))
    coupons.register(Coupon("SAVE10", "percent", 10))
    coupons.register(Coupon("TEE15", "percent", 15, category="apparel"))
    coupons.register(Coupon("FIVE", "fixed", 500))
    coupons.register(Coupon("BIG", "fixed", 10000))
    coupons.register(Coupon("TEEFIX", "fixed", 9000, category="apparel"))
    coupons.register(Coupon("MIN60", "percent", 20, min_subtotal_cents=6000, category="apparel"))
    coupons.register(Coupon("OLD", "percent", 50, expires=date(2024, 6, 30)))
    coupons.register(Coupon("GUM10", "percent", 10, category="candy"))

def cart(**items):
    c = Cart()
    for sku, q in items.items():
        c.add(sku, q)
    return c

def T(c, today=TODAY):
    t = compute_totals(c, today)
    return (t.subtotal, t.discount, t.tax, t.total)

# ---- behaviour that existed before ----
def test_no_coupon_totals_and_tax_rounding():
    assert T(cart(tee=2, mug=1)) == (6299, 0, 520, 6819)
    assert T(cart(gum=1)) == (25, 0, 2, 27)       # 2.06 cents -> 2
    assert T(cart(gum=2)) == (50, 0, 4, 54)       # 4.125 -> 4

def test_no_coupon_receipt_and_order():
    c = cart(tee=2, mug=1)
    o = place_order(c, TODAY)
    assert o.coupon_code is None
    assert render_receipt(o) == "\n".join([
        "2 x Tee @ $25.00 = $50.00",
        "1 x Mug @ $12.99 = $12.99",
        "Subtotal: $62.99",
        "Tax: $5.20",
        "Total: $68.19",
    ])

def test_empty_cart_rejected():
    with pytest.raises(ValueError):
        place_order(Cart(), TODAY)

def test_cart_basics():
    c = cart(tee=1)
    c.add("tee", 2)
    assert [(p.sku, q) for p, q in c.lines()] == [("tee", 3)]
    with pytest.raises(ValueError):
        c.add("tee", 0)
    with pytest.raises(KeyError):
        c.add("nope")
    c.remove("tee")
    assert c.lines() == []

# ---- new behaviour ----
def test_percent_all_lines_half_up():
    c = cart(tee=2, mug=1)
    c.apply_coupon("SAVE10", TODAY)
    assert T(c) == (6299, 630, 468, 6137)       # 629.9 -> 630

def test_percent_exact_half_rounds_up():
    c = cart(gum=1)
    c.apply_coupon("GUM10", TODAY)
    assert T(c) == (25, 3, 2, 24)               # 2.5 -> 3 ; tax on 22 = 1.8 -> 2

def test_percent_category_only():
    c = cart(tee=2, mug=1)
    c.apply_coupon("TEE15", TODAY)
    assert T(c) == (6299, 750, 458, 6007)

def test_fixed_and_cap():
    c = cart(tee=2, mug=1)
    c.apply_coupon("FIVE", TODAY)
    assert T(c) == (6299, 500, 478, 6277)
    c.apply_coupon("BIG", TODAY)
    assert T(c) == (6299, 6299, 0, 0)
    c.apply_coupon("TEEFIX", TODAY)
    assert T(c) == (6299, 5000, 107, 1406)   # capped at the 5000 of apparel

def test_minimum_applies_to_eligible_subtotal():
    c = cart(tee=2, mug=1)
    c.apply_coupon("MIN60", TODAY)
    assert T(c) == (6299, 0, 520, 6819)       # only 5000 eligible
    c.add("tee", 1)
    assert T(c) == (8799, 1500, 602, 7901)    # 7500 eligible, 20 %

def test_expiry_inclusive_on_apply():
    c = cart(tee=1)
    c.apply_coupon("OLD", date(2024, 6, 30))
    assert T(c, date(2024, 6, 30)) == (2500, 1250, 103, 1353)
    c2 = cart(tee=1)
    with pytest.raises(CouponError):
        c2.apply_coupon("OLD", date(2024, 7, 1))
    assert T(c2, date(2024, 7, 1)) == (2500, 0, 206, 2706)

def test_expired_by_compute_and_place():
    c = cart(tee=2, mug=1)
    c.apply_coupon("OLD", date(2024, 6, 30))
    assert T(c, date(2024, 6, 30)) == (6299, 3150, 260, 3409)
    with pytest.raises(CouponError):
        compute_totals(c, date(2024, 7, 1))
    with pytest.raises(CouponError):
        place_order(c, date(2024, 7, 1))

def test_unknown_coupon_and_failed_apply_keeps_previous():
    c = cart(tee=2, mug=1)
    c.apply_coupon("SAVE10", TODAY)
    with pytest.raises(CouponError):
        c.apply_coupon("NOPE", TODAY)
    with pytest.raises(CouponError):
        c.apply_coupon("OLD", date(2025, 1, 1))
    assert T(c) == (6299, 630, 468, 6137)

def test_replace_and_remove():
    c = cart(tee=2, mug=1)
    c.apply_coupon("SAVE10", TODAY)
    c.apply_coupon("FIVE", TODAY)
    assert T(c)[1] == 500
    c.remove_coupon()
    assert T(c) == (6299, 0, 520, 6819)
    c.remove_coupon()

def test_discount_tracks_cart_changes():
    c = cart(tee=1)
    c.apply_coupon("SAVE10", TODAY)
    assert T(c)[1] == 250
    c.add("mug", 1)
    assert T(c)[1] == 380      # 379.9
    c.remove("tee")
    assert T(c)[1] == 130      # 129.9

def test_order_and_receipt_with_discount():
    c = cart(tee=2, mug=1)
    c.apply_coupon("SAVE10", TODAY)
    o = place_order(c, TODAY)
    assert o.coupon_code == "SAVE10"
    assert o.totals.total == 6137
    assert render_receipt(o) == "\n".join([
        "2 x Tee @ $25.00 = $50.00",
        "1 x Mug @ $12.99 = $12.99",
        "Subtotal: $62.99",
        "Discount (SAVE10): -$6.30",
        "Tax: $4.68",
        "Total: $61.37",
    ])
    c.add("tee", 5)    # later cart edits must not change the placed order
    assert render_receipt(o).count("\n") == 5

def test_zero_discount_has_no_receipt_line_but_records_code():
    c = cart(tee=2, mug=1)
    c.apply_coupon("MIN60", TODAY)
    o = place_order(c, TODAY)
    assert o.coupon_code == "MIN60"
    assert "Discount" not in render_receipt(o)
    assert render_receipt(o).endswith("Total: $68.19")

def test_full_discount_receipt():
    c = cart(mug=1)
    c.apply_coupon("BIG", TODAY)
    r = render_receipt(place_order(c, TODAY))
    assert "Discount (BIG): -$12.99" in r.split("\n")
    assert r.endswith("Tax: $0.00\nTotal: $0.00")
