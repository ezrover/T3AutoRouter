"""humanize(n, binary=False) -> text.

Picks the largest unit (see units.DECIMAL / units.BINARY) in which the value is
at least 1, shows the value with exactly one decimal place rounded half up
("1.5 GB", "1.3 kB" for 1250), except plain bytes which have no decimals
("512 B"). If rounding makes the value reach the size of the next unit
(1000 decimal, 1024 binary) the next unit is used instead, so 999950 bytes is
"1.0 MB", never "1000.0 kB". Above TB/TiB the unit stays TB/TiB.
Negative n raises ValueError.
"""
from decimal import ROUND_HALF_UP, Decimal

from units import BINARY, DECIMAL


def humanize(n: int, binary: bool = False) -> str:
    if n < 0:
        raise ValueError("negative size")
    table = BINARY if binary else DECIMAL
    if n < table[1][1]:
        return f"{n} B"
    idx = 1
    for k, (_, cand_size) in enumerate(table):
        if n >= cand_size:
            idx = k
    while True:
        name, size = table[idx]
        v = (Decimal(n) / size).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
        if idx + 1 < len(table) and v * size >= table[idx + 1][1]:
            idx += 1
            continue
        return f"{v} {name}"
