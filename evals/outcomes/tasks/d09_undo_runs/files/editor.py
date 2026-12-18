"""Editor facade over TextBuffer + History.

type(s)       insert s at the cursor, cursor moves to its end. Consecutive
              type() calls form one undo step.
backspace(n)  delete up to n characters before the cursor (n >= 1). Consecutive
              backspace() calls form one undo step. Does nothing (and records
              nothing) at the start of the text.
move(pos)     set the cursor (clamped to the text). Ends the current run.
undo()/redo() return True if something was undone/redone, else False. Both end
              the current run. undo restores the text and the cursor to what
              they were before that step; redo restores them to just after it.
mark()        explicitly ends the current run.
An edit made after undo discards everything that could have been redone.
"""
from buffer import TextBuffer
from commands import Command
from history import History


class Editor:
    def __init__(self, text="", limit=100):
        self.buf = TextBuffer(text)
        self.hist = History(limit)

    @property
    def text(self):
        return self.buf.text

    @property
    def cursor(self):
        return self.buf.cursor

    def type(self, s):
        if not s:
            return
        c = self.buf.cursor
        cmd = Command("insert", c, s, c, c + len(s))
        cmd.apply(self.buf)
        self.hist.push(cmd, coalesce=True)

    def backspace(self, n=1):
        c = self.buf.cursor
        n = min(n, c)
        if n <= 0:
            return
        removed = self.buf.text[c - n:c]
        cmd = Command("delete", c - n, removed, c, c - n)
        cmd.apply(self.buf)
        self.hist.push(cmd, coalesce=True)

    def move(self, pos):
        self.buf.set_cursor(pos)
        self.hist.break_run()

    def mark(self):
        self.hist.break_run()

    def undo(self):
        cmd = self.hist.pop_undo()
        if cmd is None:
            return False
        cmd.revert(self.buf)
        return True

    def redo(self):
        cmd = self.hist.pop_redo()
        if cmd is None:
            return False
        cmd.apply(self.buf)
        return True
