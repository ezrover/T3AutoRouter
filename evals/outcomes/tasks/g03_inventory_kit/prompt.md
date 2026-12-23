Warehouse tooling ticket. Four helper modules need work; each one is standalone. Follow the docstrings (names and signatures stay; `test_visible.py` shows the call style):

- `sku.py`: SKU creation and validation is not written yet.
- `pricing.py`: bulk-discount prices and totals come out wrong around the quantity breaks and in cents, and the "how many can we buy with this budget" helper gives wrong answers for some price lists.
- `reorder.py`: the reorder helpers are not written yet.
- `csvio.py`: the reader breaks on quoted fields, and we need a matching writer. `read_rows` must keep returning a list of dicts.

Standard library only.
