from errors import OutOfStock


class Warehouse:
    def __init__(self, name, stock=None):
        self.name = name
        self.stock = dict(stock or {})

    def available(self, sku) -> int:
        return self.stock.get(sku, 0)

    def take(self, sku, qty):
        if qty > self.available(sku):
            raise OutOfStock(f"{self.name}: {sku}")
        self.stock[sku] = self.available(sku) - qty

    def put(self, sku, qty):
        self.stock[sku] = self.available(sku) + qty
