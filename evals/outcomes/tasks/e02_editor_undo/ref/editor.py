"""Editor model: a buffer, a cursor and an optional selection."""
from contextlib import contextmanager

from buffer import TextBuffer

MAX_HISTORY = 100


class _Step:
    def __init__(self, kind, before, after):
        self.kind = kind
        self.before = before
        self.after = after


class Editor:
    def __init__(self, text=""):
        self.buf = TextBuffer(text)
        self.cursor = len(text)
        self.selection = None  # None or (start, end) with start < end
        self._undo = []
        self._redo = []
        self._open = None  # step that the next mergeable edit may extend
        self._depth = 0
        self._group_step = None

    @property
    def text(self):
        return self.buf.text

    def _state(self):
        return (self.buf.text, self.cursor, self.selection)

    def _apply(self, st):
        self.buf.text, self.cursor, self.selection = st

    def _commit(self, kind, before, mergeable):
        after = self._state()
        if self._depth:
            if self._group_step is None:
                self._group_step = _Step("group", before, after)
            else:
                self._group_step.after = after
            self._redo = []
            return
        if mergeable and self._open is not None and self._open.kind == kind \
                and self._open.after[1] == before[1] and self._open.after[0] == before[0] \
                and self._open is (self._undo[-1] if self._undo else None):
            self._open.after = after
        else:
            step = _Step(kind, before, after)
            self._push(step)
            self._open = step if mergeable else None
        self._redo = []

    def _push(self, step):
        self._undo.append(step)
        if len(self._undo) > MAX_HISTORY:
            del self._undo[0]

    def move_to(self, pos):
        self._open = None
        self.cursor = max(0, min(pos, len(self.buf)))
        self.selection = None

    def select(self, start, end):
        self._open = None
        start, end = sorted((max(0, start), min(end, len(self.buf))))
        self.selection = (start, end) if start < end else None
        self.cursor = end if self.selection else start

    def type(self, s):
        """Insert s at the cursor, replacing the selection if there is one."""
        if not s and not self.selection:
            return
        before = self._state()
        had_sel = bool(self.selection)
        if self.selection:
            a, b = self.selection
            self.buf.delete(a, b)
            self.cursor = a
            self.selection = None
        self.buf.insert(self.cursor, s)
        self.cursor += len(s)
        self._commit("type", before, mergeable=not had_sel and "\n" not in s)

    def backspace(self):
        """Delete the selection, or the character before the cursor."""
        before = self._state()
        if self.selection:
            a, b = self.selection
            self.buf.delete(a, b)
            self.cursor = a
            self.selection = None
            self._commit("backspace", before, mergeable=False)
        elif self.cursor > 0:
            self.buf.delete(self.cursor - 1, self.cursor)
            self.cursor -= 1
            self._commit("backspace", before, mergeable=True)

    def replace_all(self, old, new):
        """Replace every occurrence of old (non-empty); clamps cursor, clears selection."""
        if old not in self.buf.text:
            return
        before = self._state()
        self.buf.text = self.buf.text.replace(old, new)
        self.cursor = min(self.cursor, len(self.buf))
        self.selection = None
        self._commit("replace", before, mergeable=False)

    @contextmanager
    def group(self):
        if self._depth == 0:
            self._open = None
            self._group_step = None
        self._depth += 1
        try:
            yield
        finally:
            self._depth -= 1
            if self._depth == 0:
                if self._group_step is not None:
                    self._push(self._group_step)
                self._group_step = None
                self._open = None

    def undo(self):
        if not self._undo:
            return False
        step = self._undo.pop()
        self._apply(step.before)
        self._redo.append(step)
        self._open = None
        return True

    def redo(self):
        if not self._redo:
            return False
        step = self._redo.pop()
        self._apply(step.after)
        self._undo.append(step)
        self._open = None
        return True
