"""Editor model: a buffer, a cursor and an optional selection."""
from buffer import TextBuffer


class Editor:
    def __init__(self, text=""):
        self.buf = TextBuffer(text)
        self.cursor = len(text)
        self.selection = None  # None or (start, end) with start < end

    @property
    def text(self):
        return self.buf.text

    def move_to(self, pos):
        self.cursor = max(0, min(pos, len(self.buf)))
        self.selection = None

    def select(self, start, end):
        start, end = sorted((max(0, start), min(end, len(self.buf))))
        self.selection = (start, end) if start < end else None
        self.cursor = end if self.selection else start

    def type(self, s):
        """Insert s at the cursor, replacing the selection if there is one."""
        if self.selection:
            a, b = self.selection
            self.buf.delete(a, b)
            self.cursor = a
            self.selection = None
        self.buf.insert(self.cursor, s)
        self.cursor += len(s)

    def backspace(self):
        """Delete the selection, or the character before the cursor."""
        if self.selection:
            a, b = self.selection
            self.buf.delete(a, b)
            self.cursor = a
            self.selection = None
        elif self.cursor > 0:
            self.buf.delete(self.cursor - 1, self.cursor)
            self.cursor -= 1

    def replace_all(self, old, new):
        """Replace every occurrence of old (non-empty); clamps cursor, clears selection."""
        if old not in self.buf.text:
            return
        self.buf.text = self.buf.text.replace(old, new)
        self.cursor = min(self.cursor, len(self.buf))
        self.selection = None
