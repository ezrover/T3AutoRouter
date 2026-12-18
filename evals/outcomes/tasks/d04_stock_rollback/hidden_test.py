import pytest
from allocator import Allocator
from errors import OutOfStock
from orders import cancel_order, place_order
from reservation import Book
from warehouse import Warehouse


def setup():
    a = Warehouse("A", {"x": 5, "z": 4})
    b = Warehouse("B", {"x": 4, "y": 3})
    c = Warehouse("C", {"x": 20})
    return Allocator([a, b, c]), Book(), (a, b, c)


def snap(whs):
    return [dict(w.stock) for w in whs]


def test_whole_line_preferred_exact_fit():
    al, bk, (a, b, c) = setup()
    assert al.plan("x", 5) == [("A", 5)]          # exact fit on highest priority
    assert al.plan("x", 6) == [("C", 6)]          # none of A, B alone; C can


def test_split_greedy():
    al, bk, (a, b, c) = setup()
    c.stock["x"] = 0
    assert al.plan("x", 9) == [("A", 5), ("B", 4)]
    with pytest.raises(OutOfStock):
        al.plan("x", 10)


def test_split_order_records_all_parts():
    al, bk, (a, b, c) = setup()
    c.stock["x"] = 0
    r = place_order(al, bk, "o", [("x", 8)])
    assert sorted(r) == [("A", "x", 5), ("B", "x", 3)]
    assert a.stock["x"] == 0 and b.stock["x"] == 1


def test_failure_after_split_restores_everything_and_allows_retry():
    al, bk, (a, b, c) = setup()
    c.stock["x"] = 0
    before = snap((a, b, c))
    with pytest.raises(OutOfStock):
        place_order(al, bk, "o", [("x", 8), ("y", 2), ("y", 2)])
    assert snap((a, b, c)) == before
    assert not bk.has("o")
    b.stock["y"] = 4
    r = place_order(al, bk, "o", [("x", 8), ("y", 2), ("y", 2)])
    assert bk.status("o") == "confirmed"
    assert sum(q for _, s, q in r if s == "y") == 4
    assert sum(q for _, s, q in r if s == "x") == 8


def test_same_sku_on_several_lines_all_recorded():
    al, bk, (a, b, c) = setup()
    r = place_order(al, bk, "o", [("z", 1), ("z", 2)])
    assert sum(q for _, s, q in r if s == "z") == 3
    assert a.stock["z"] == 1
    cancel_order(al, bk, "o")
    assert a.stock["z"] == 4


def test_cancel_restores_split_and_is_idempotent():
    al, bk, (a, b, c) = setup()
    c.stock["x"] = 0
    before = snap((a, b, c))
    place_order(al, bk, "o", [("x", 8), ("y", 1)])
    cancel_order(al, bk, "o")
    assert snap((a, b, c)) == before
    cancel_order(al, bk, "o")
    assert snap((a, b, c)) == before
    assert bk.status("o") == "cancelled"


def test_cancelled_id_cannot_be_reused_and_unknown_cancel():
    al, bk, (a, b, c) = setup()
    place_order(al, bk, "o", [("y", 1)])
    cancel_order(al, bk, "o")
    with pytest.raises(ValueError):
        place_order(al, bk, "o", [("y", 1)])
    with pytest.raises(KeyError):
        cancel_order(al, bk, "nope")


def test_confirmed_replay_returns_same_without_taking():
    al, bk, (a, b, c) = setup()
    r1 = place_order(al, bk, "o", [("y", 2)])
    r2 = place_order(al, bk, "o", [("y", 2)])
    assert r1 == r2 and b.stock["y"] == 1


def test_bad_qty_touches_nothing():
    al, bk, (a, b, c) = setup()
    before = snap((a, b, c))
    for bad in (0, -1):
        with pytest.raises(ValueError):
            place_order(al, bk, "o", [("y", 1), ("y", bad)])
    assert snap((a, b, c)) == before and not bk.has("o")


def test_unknown_sku_is_out_of_stock_and_clean():
    al, bk, (a, b, c) = setup()
    before = snap((a, b, c))
    with pytest.raises(OutOfStock):
        place_order(al, bk, "o", [("y", 1), ("nope", 1)])
    assert snap((a, b, c)) == before and not bk.has("o")
    assert "nope" not in a.stock


def test_plan_does_not_modify_stock():
    al, bk, (a, b, c) = setup()
    before = snap((a, b, c))
    al.plan("x", 25)
    assert snap((a, b, c)) == before
