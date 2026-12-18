"""A document: an editor plus a saved copy."""
from editor import Editor


class Document:
    def __init__(self, text=""):
        self.editor = Editor(text)
        self.saved_text = text

    @property
    def dirty(self):
        return self.editor.text != self.saved_text

    def save(self):
        self.saved_text = self.editor.text

    def type(self, s):
        self.editor.type(s)

    def backspace(self):
        self.editor.backspace()
