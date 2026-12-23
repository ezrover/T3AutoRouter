import pytest
from allocator import Allocator
from errors import OutOfStock
from orders import cancel_order, place_order
from reservation import Book
from warehouse import Warehouse


def setup():
    a = Warehouse("A", {"x": 5})
    b = Warehouse("B", {"x": 10, "y": 3})
    return Allocator([a, b]), Book(), a, b


def test_simple_place_and_cancel():
    al, bk, a, b = setup()
    r = place_order(al, bk, "o1", [("y", 2)])
    assert r == [("B", "y", 2)] and b.stock["y"] == 1
    cancel_order(al, bk, "o1")
    assert b.stock["y"] == 3


def test_out_of_stock():
    al, bk, a, b = setup()
    with pytest.raises(OutOfStock):
        place_order(al, bk, "o1", [("x", 100)])
    assert a.stock["x"] == 5


def test_idempotent():
    al, bk, a, b = setup()
    place_order(al, bk, "o1", [("x", 2)])
    place_order(al, bk, "o1", [("x", 2)])
    assert a.stock["x"] == 3
