class TextBuffer:
    """Plain text plus a cursor (0 <= cursor <= len(text))."""

    def __init__(self, text=""):
        self.text = text
        self.cursor = len(text)

    def insert(self, pos, s):
        self.text = self.text[:pos] + s + self.text[pos:]

    def delete(self, pos, n):
        removed = self.text[pos:pos + n]
        self.text = self.text[:pos] + self.text[pos + n:]
        return removed

    def set_cursor(self, pos):
        self.cursor = max(0, min(pos, len(self.text)))
