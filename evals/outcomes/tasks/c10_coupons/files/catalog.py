from dataclasses import dataclass


@dataclass(frozen=True)
class Product:
    sku: str
    name: str
    price_cents: int
    category: str


_PRODUCTS = {}


def add_product(product):
    _PRODUCTS[product.sku] = product


def get_product(sku):
    try:
        return _PRODUCTS[sku]
    except KeyError:
        raise KeyError(f"unknown sku: {sku}") from None


def clear():
    _PRODUCTS.clear()
