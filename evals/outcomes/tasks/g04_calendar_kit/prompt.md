The calendar-export service is built from five small standalone modules and none of them is production ready. Please bring each one in line with its docstring (names and signatures stay; `test_visible.py` shows the call style):

- `durations.py`: reading and printing durations like `1h30m` is not written yet.
- `recurrence.py`: monthly and yearly repeats drift or crash for dates near the end of a month and on 29 February.
- `workdays.py`: working-day arithmetic is not written yet.
- `slots.py`: the free-time finder returns wrong gaps when meetings overlap, are given out of order, or run outside the working day.
- `icsfold.py`: line folding for the `.ics` export is not written yet.

Each module stands on its own. Standard library only.
