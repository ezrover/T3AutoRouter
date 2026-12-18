"""In-memory item store."""
from models import Item


class ItemStore:
    def __init__(self):
        self._items = {}
        self._next_id = 1

    def add(self, name, category, price_cents, tags=()):
        item = Item(self._next_id, name, category, price_cents, frozenset(tags))
        self._items[item.id] = item
        self._next_id += 1
        return item

    def get(self, item_id):
        return self._items.get(item_id)

    def delete(self, item_id):
        return self._items.pop(item_id, None) is not None

    def all(self):
        """All items, ordered by id."""
        return [self._items[k] for k in sorted(self._items)]
