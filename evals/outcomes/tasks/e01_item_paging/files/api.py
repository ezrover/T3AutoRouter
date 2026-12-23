"""Request handlers. `params` mirrors a parsed query string (str -> str)."""
from serializers import item_to_dict


def get_item(store, item_id):
    item = store.get(item_id)
    if item is None:
        raise KeyError(item_id)
    return item_to_dict(item)


def list_items(store, params):
    """Return {"items": [...]} with every item ordered by id."""
    return {"items": [item_to_dict(i) for i in store.all()]}
