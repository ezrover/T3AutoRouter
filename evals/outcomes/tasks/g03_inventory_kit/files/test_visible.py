import csvio
import pricing
import reorder
import sku


def test_sku():
    assert sku.make_sku("AB", 1) == "AB-000001-8"
    assert sku.valid_sku("AB-000001-8") and not sku.valid_sku("AB-000001-9")


def test_pricing():
    assert pricing.unit_price([(1, 100), (10, 80)], 3) == 100


def test_reorder():
    assert reorder.reorder_qty(5, [2, 2], 3, 1) == 3


def test_csv():
    assert csvio.read_rows("a,b\n1,2\n") == [{"a": "1", "b": "2"}]
