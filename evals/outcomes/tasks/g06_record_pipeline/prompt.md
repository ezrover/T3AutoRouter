Data-import ticket. The record-processing pipeline is made of five standalone helpers, and we want each one working as its docstring describes (names and signatures stay; `test_visible.py` shows the call style):

- `flatten.py`: turning nested JSON-like data into flat path keys and back is not written yet.
- `dedupe.py`: duplicate removal treats `"Bob"` and `" bob "` as different people, crashes when a record lacks a key field, and does not follow the keep-first / keep-last rule we agreed on.
- `validate.py`: record validation against a field schema is not written yet.
- `sortkeys.py`: natural sorting (`item2` before `item10`) mishandles letter case, some non-ASCII characters, and ties.
- `batcher.py`: splitting a stream of strings into upload batches is not written yet.

The modules are independent of each other. Standard library only.
