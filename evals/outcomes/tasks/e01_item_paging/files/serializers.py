"""Item -> JSON-able dict."""


def item_to_dict(item):
    return {
        "id": item.id,
        "name": item.name,
        "category": item.category,
        "price_cents": item.price_cents,
        "tags": sorted(item.tags),
    }
