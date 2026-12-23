from checkout import invoice

def inv(items, d=0, t=0):
    return invoice(items, d, t)

def test_basic():
    r = inv([{"price": 19.99, "qty": 3}, {"price": "5.00", "qty": 1}], 10, 8)
    assert r["subtotal"] == 5997 + 500
    assert r["discount"] == 650   # 6497 * 0.10 = 649.7 -> 650
    assert r["taxable"] == 5847
    assert r["tax"] == 468        # 5847 * 0.08 = 467.76 -> 468
    assert r["total"] == 6315

def test_line_half_up_float_price():
    assert inv([{"price": 2.675, "qty": 1}])["subtotal"] == 268
    assert inv([{"price": 1.005, "qty": 1}])["subtotal"] == 101

def test_line_qty_multiplication():
    # 0.1 * 3 must be exactly 30 cents, 1.005*10 = 10.05
    assert inv([{"price": 0.1, "qty": 3}])["subtotal"] == 30
    assert inv([{"price": 1.005, "qty": 10}])["subtotal"] == 1005
    assert inv([{"price": "0.125", "qty": 4}])["subtotal"] == 50

def test_tax_half_up_not_bankers():
    r = inv([{"price": 10, "qty": 1}], 0, 8.25)   # 82.5 cents
    assert r["tax"] == 83 and r["total"] == 1083

def test_tax_half_up_float_artifact():
    r = inv([{"price": 10.00, "qty": 1}], 0, 8.875)  # 88.75
    assert r["tax"] == 89
    r = inv([{"price": 0.5, "qty": 1}], 0, 1)  # 0.5 cents -> 1
    assert r["tax"] == 1

def test_discount_half_up():
    r = inv([{"price": 0.05, "qty": 1}], 50, 0)  # 2.5 cents -> 3
    assert r["discount"] == 3 and r["taxable"] == 2 and r["total"] == 2
    r = inv([{"price": 0.15, "qty": 1}], 50, 0)  # 7.5 -> 8
    assert r["discount"] == 8
    r = inv([{"price": 0.25, "qty": 1}], 50, 0)  # 12.5 -> 13 (bankers gives 12)
    assert r["discount"] == 13

def test_float_artifact_in_percent():
    # 1.15 dollars = 115 cents; 10% = 11.5 -> 12
    assert inv([{"price": 1.15, "qty": 1}], 10, 0)["discount"] == 12
    # 4.35 -> 435 * 7.5% = 32.625 -> 33
    assert inv([{"price": 4.35, "qty": 1}], 0, 7.5)["tax"] == 33

def test_zero_and_empty():
    r = inv([])
    assert r == {"subtotal": 0, "discount": 0, "taxable": 0, "tax": 0, "total": 0}

def test_ints_are_ints():
    r = inv([{"price": 3, "qty": 2}], 15, 5)
    assert all(type(v) is int for v in r.values())
    assert r["subtotal"] == 600 and r["discount"] == 90 and r["taxable"] == 510
    assert r["tax"] == 26   # 25.5 -> 26
    assert r["total"] == 536

def test_string_rate_free_many_items():
    items = [{"price": "0.333", "qty": 3}] * 5   # each line 0.999 -> 100 cents
    r = inv(items, 0, 0)
    assert r["subtotal"] == 500
