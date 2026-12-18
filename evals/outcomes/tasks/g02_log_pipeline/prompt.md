We are building a small log-analysis tool out of four independent helpers. Please finish them according to the docstrings (keep names and signatures; `test_visible.py` shows how they are called):

- `logparse.py`: `parse_line` is not written yet.
- `window.py`: the per-window event counts skip quiet periods and the windows do not line up with the clock; the "busiest window" pick is also unreliable when two windows tie.
- `redact.py`: `redact` is not written yet (we need it before logs leave the building).
- `topk.py`: the most-common-words report works but ties come out in arbitrary order and quoted words are counted separately. We also want a reusable `WordCounter` so we can feed lines in as they arrive; `top_words` must keep working for existing callers.

The modules do not depend on each other. Standard library only.
