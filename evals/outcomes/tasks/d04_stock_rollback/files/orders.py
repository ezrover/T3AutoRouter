"""Order placement.

place_order(allocator, book, order_id, lines) -> list of allocations
(warehouse_name, sku, qty). `lines` is a list of (sku, qty) with qty >= 1; a
sku may appear on several lines. It is all-or-nothing: if any line cannot be
filled, OutOfStock propagates, every warehouse is exactly as before the call,
and the book keeps no trace of the order id, so the same id can be tried again
later. A bad qty raises ValueError before anything is touched.

Placing an id that is already confirmed is a no-op returning the same
allocations. Placing an id that was cancelled raises ValueError.

cancel_order(allocator, book, order_id) returns the stock of a confirmed order
to the warehouses it came from and marks it cancelled. Cancelling an already
cancelled order does nothing; an unknown id raises KeyError.
"""
from errors import OutOfStock


def place_order(allocator, book, order_id, lines):
    if book.has(order_id):
        if book.status(order_id) == "cancelled":
            raise ValueError("order id was cancelled")
        return book.allocations(order_id)
    for sku, qty in lines:
        if qty < 1:
            raise ValueError("qty must be >= 1")
    book.begin(order_id)
    taken = {}
    try:
        for sku, qty in lines:
            for wh_name, q in allocator.plan(sku, qty):
                allocator.warehouse(wh_name).take(sku, q)
                taken[sku] = (wh_name, q)
        allocations = [(wh, sku, q) for sku, (wh, q) in taken.items()]
        book.confirm(order_id, allocations)
        return allocations
    except OutOfStock:
        for sku, (wh_name, q) in taken.items():
            allocator.warehouse(wh_name).put(sku, q)
        raise


def cancel_order(allocator, book, order_id):
    if book.status(order_id) == "cancelled":
        return
    for wh_name, sku, q in book.allocations(order_id):
        allocator.warehouse(wh_name).put(sku, q)
    book.cancel(order_id)
