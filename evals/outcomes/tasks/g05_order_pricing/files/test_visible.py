import allocation
import coupons
import invoice_text
import shipping
import tax


def test_tax():
    assert tax.tax_on_net(1000, 1000) == 100


def test_allocation():
    assert allocation.allocate(5, [1, 1]) == [3, 2]


def test_shipping():
    assert shipping.shipping_cost(100, "local") == 450


def test_coupons():
    assert coupons.apply_coupons(1000, [{"code": "A", "kind": "fixed", "value": 100}]) == (900, [("A", 100)])


def test_invoice_default_layout():
    out = invoice_text.render_invoice([("Widget", 2, 1250)])
    assert out == ("Widget                     2 x   $12.50 =    $25.00\n"
                   + "-" * 51 + "\n"
                   + "TOTAL" + " " * 37 + "   $25.00\n")
