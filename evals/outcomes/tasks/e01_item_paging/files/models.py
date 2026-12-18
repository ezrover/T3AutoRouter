"""Catalogue item model."""
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Item:
    id: int
    name: str
    category: str
    price_cents: int
    tags: frozenset = field(default_factory=frozenset)
