"""Decides which warehouses supply a line.

Warehouses are kept in priority order. For a line (sku, qty):
  1. if some warehouse can supply the whole quantity, the highest-priority such
     warehouse supplies all of it;
  2. otherwise the line is split greedily, taking as much as possible from each
     warehouse in priority order until qty is met.
If total stock across warehouses is below qty, OutOfStock is raised and nothing
changes. plan() only looks at current stock; it never modifies it.
"""
from errors import OutOfStock


class Allocator:
    def __init__(self, warehouses):
        self._wh = list(warehouses)

    def warehouse(self, name):
        return next(w for w in self._wh if w.name == name)

    def plan(self, sku, qty):
        for w in self._wh:
            if w.available(sku) >= qty:
                return [(w.name, qty)]
        out, need = [], qty
        for w in self._wh:
            got = min(need, w.available(sku))
            if got:
                out.append((w.name, got))
                need -= got
        if need:
            raise OutOfStock(sku)
        return out
