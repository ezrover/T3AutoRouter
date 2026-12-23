"""Undo/redo history with run coalescing.

push(cmd, coalesce): record an executed command. If `coalesce` is true and the
previous command on the undo stack is the same kind and adjacent (an insert
that starts exactly where the previous insert ended, or a delete whose range
ends exactly where the previous delete started), the two become ONE undo step;
the merged step keeps the earlier cursor_before and takes the later
cursor_after. Any push clears the redo stack. The history keeps at most
`limit` undo steps; the oldest are dropped first.

Undoing/redoing returns the command to apply/revert, or None when empty.
Nothing outside History may change a command after it was pushed.
"""
from commands import Command


class History:
    def __init__(self, limit=100):
        self.limit = limit
        self._undo = []
        self._redo = []
        self._open = None   # last command pushed, while a run may continue

    def _mergeable(self, prev, cmd):
        if prev is None or prev.kind != cmd.kind:
            return False
        if cmd.kind == "insert":
            return cmd.pos == prev.pos + len(prev.text)
        return cmd.pos + len(cmd.text) == prev.pos

    def push(self, cmd: Command, coalesce=False):
        if coalesce and self._open is not None and self._undo and self._undo[-1] is self._open \
                and self._mergeable(self._open, cmd):
            prev = self._open
            if cmd.kind == "insert":
                prev.text += cmd.text
            else:
                prev.pos = cmd.pos
                prev.text = cmd.text + prev.text
            prev.cursor_after = cmd.cursor_after
            return
        self._undo.append(cmd)
        self._redo.clear()
        if len(self._undo) > self.limit:
            self._undo.pop(0)
        self._open = cmd

    def break_run(self):
        self._open = None

    def pop_undo(self):
        if not self._undo:
            return None
        cmd = self._undo.pop()
        self._redo.append(cmd)
        self._open = None
        return cmd

    def pop_redo(self):
        if not self._redo:
            return None
        cmd = self._redo.pop()
        self._undo.append(cmd)
        self._open = None
        return cmd
