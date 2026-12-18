"""A document: an editor plus a saved copy."""
from editor import Editor


class Document:
    def __init__(self, text=""):
        self.editor = Editor(text)
        self.saved_text = text
        self.dirty = False

    def save(self):
        self.saved_text = self.editor.text
        self.dirty = False

    def type(self, s):
        self.editor.type(s)
        self.dirty = True

    def backspace(self):
        self.editor.backspace()
        self.dirty = True
