"""Recorded sequences of editor operations."""


class Macro:
    def __init__(self):
        self.ops = []

    def type(self, s):
        self.ops.append(("type", s))
        return self

    def backspace(self):
        self.ops.append(("backspace",))
        return self

    def move_to(self, pos):
        self.ops.append(("move_to", pos))
        return self

    def play(self, editor):
        with editor.group():
            for op in self.ops:
                getattr(editor, op[0])(*op[1:])
