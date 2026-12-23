Our ops scripts pull in four small helper modules and all four have problems. Please get them working according to the docstrings in each module (keep the existing function names and signatures; `test_visible.py` shows the call style):

- `money.py`: `parse_money` and `format_money` are not written yet.
- `cronfield.py`: cron fields like `*/15`, `1-5` and `10/20` expand to the wrong minutes or hours, and bad input is not rejected.
- `wrap.py`: `wrap` is not written yet.
- `inicfg.py`: comments inside config values are mangled, and we need a per-section view of the parsed file as well as the flat one we use today (the flat one must keep working for existing callers).

Each module is independent. Standard library only.
