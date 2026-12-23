from catalog import get_product


class Cart:
    def __init__(self):
        self._qty = {}

    def add(self, sku, qty=1):
        if qty <= 0:
            raise ValueError("qty must be positive")
        get_product(sku)
        self._qty[sku] = self._qty.get(sku, 0) + qty

    def remove(self, sku):
        self._qty.pop(sku, None)

    def lines(self):
        """List of (Product, qty) in insertion order."""
        return [(get_product(sku), q) for sku, q in self._qty.items()]
