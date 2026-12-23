"""Book of orders. Each order has status 'pending', 'confirmed' or 'cancelled'
and a list of allocations (warehouse_name, sku, qty)."""


class Book:
    def __init__(self):
        self._orders = {}

    def has(self, order_id):
        return order_id in self._orders

    def begin(self, order_id):
        self._orders[order_id] = {"status": "pending", "allocations": []}

    def confirm(self, order_id, allocations):
        self._orders[order_id] = {"status": "confirmed", "allocations": list(allocations)}

    def cancel(self, order_id):
        self._orders[order_id]["status"] = "cancelled"

    def status(self, order_id):
        return self._orders[order_id]["status"]

    def allocations(self, order_id):
        return list(self._orders[order_id]["allocations"])
