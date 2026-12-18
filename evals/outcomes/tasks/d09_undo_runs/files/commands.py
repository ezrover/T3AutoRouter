"""Edit commands. An Insert puts `text` at `pos`; a Delete removes the
characters `text` that stood at `pos`. cursor_before/cursor_after are the
cursor positions just before the edit and just after it."""
from dataclasses import dataclass


@dataclass
class Command:
    kind: str            # "insert" or "delete"
    pos: int
    text: str
    cursor_before: int
    cursor_after: int

    def apply(self, buf):
        if self.kind == "insert":
            buf.insert(self.pos, self.text)
        else:
            buf.delete(self.pos, len(self.text))
        buf.set_cursor(self.cursor_after)

    def revert(self, buf):
        if self.kind == "insert":
            buf.delete(self.pos, len(self.text))
        else:
            buf.insert(self.pos, self.text)
        buf.set_cursor(self.cursor_before)
