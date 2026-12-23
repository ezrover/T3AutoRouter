from machine import GuardFailed, InvalidTransition
from orders import Order
import pytest


def test_happy_path():
    o = Order()
    assert o.pay(500) == 500
    assert o.ship(" 1 Main St ") == "TRK00001"
    o.deliver()
    assert o.state == "delivered" and o.data["address"] == "1 Main St"
    assert [h[1] for h in o.history] == ["pay", "ship", "deliver"]


def test_invalid():
    o = Order()
    with pytest.raises(InvalidTransition):
        o.ship("x")
    with pytest.raises(GuardFailed):
        o.pay(0)
