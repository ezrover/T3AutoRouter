"""Plain text storage."""


class TextBuffer:
    def __init__(self, text=""):
        self.text = text

    def insert(self, pos, s):
        self.text = self.text[:pos] + s + self.text[pos:]

    def delete(self, start, end):
        self.text = self.text[:start] + self.text[end:]

    def __len__(self):
        return len(self.text)
