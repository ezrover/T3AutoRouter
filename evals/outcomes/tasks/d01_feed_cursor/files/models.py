from dataclasses import dataclass


@dataclass(frozen=True)
class Item:
    id: int
    score: int
    tags: tuple = ()
    title: str = ""
