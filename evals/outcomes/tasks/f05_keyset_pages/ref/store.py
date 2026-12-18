"""In-memory item store.

Item = {"id": int, "name": str, "score": int, "tags": list[str]}.
add(name, score, tags=()) assigns ids 1, 2, 3, ... in order and never reuses an
id, even after remove(). remove(id) returns True when something was removed.
all() returns the items in insertion order as copies; changing them or the list
never changes the store. Listing through query.py never reorders the store.
"""


class Store:
    def __init__(self):
        self.items = []
        self._next = 1

    def add(self, name, score, tags=()):
        item = {"id": self._next, "name": name, "score": score, "tags": list(tags)}
        self._next += 1
        self.items.append(item)
        return item["id"]

    def remove(self, item_id):
        for i, it in enumerate(self.items):
            if it["id"] == item_id:
                del self.items[i]
                return True
        return False

    def all(self):
        return [{**i, "tags": list(i["tags"])} for i in self.items]
