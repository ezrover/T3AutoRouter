"""In-memory item store."""
from models import Item


class ItemStore:
    def __init__(self):
        self._items = {}

    def add(self, item: Item):
        self._items[item.id] = item

    def remove(self, item_id: int):
        self._items.pop(item_id, None)

    def update_score(self, item_id: int, score: int):
        old = self._items[item_id]
        self._items[item_id] = Item(old.id, score, old.tags, old.title)

    def all_sorted(self):
        """Feed order: score descending, ties broken by id ascending."""
        return sorted(self._items.values(), key=lambda i: (-i.score, i.id))
