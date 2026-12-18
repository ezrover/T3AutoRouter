class JSONParseError(ValueError):
    def __init__(self, message, offset, line, column):
        super().__init__("%s at line %d column %d" % (message, line, column))
        self.message = message
        self.offset = offset
        self.line = line
        self.column = column


WS = " \t\n\r"
ESC = {'"': '"', "\\": "\\", "/": "/", "b": "\b", "f": "\f", "n": "\n", "r": "\r", "t": "\t"}
HEX = set("0123456789abcdefABCDEF")


class _P:
    def __init__(self, text):
        self.s = text
        self.i = 0

    def err(self, msg, off=None):
        off = self.i if off is None else off
        before = self.s[:off]
        line = before.count("\n") + 1
        col = off - (before.rfind("\n") + 1) + 1
        raise JSONParseError(msg, off, line, col)

    def ws(self):
        s = self.s
        while self.i < len(s) and s[self.i] in WS:
            self.i += 1

    def value(self):
        self.ws()
        s = self.s
        if self.i >= len(s):
            self.err("unexpected end")
        c = s[self.i]
        if c == "{":
            return self.obj()
        if c == "[":
            return self.arr()
        if c == '"':
            return self.string()
        if c == "-" or c.isascii() and c.isdigit():
            return self.number()
        for lit, val in (("true", True), ("false", False), ("null", None)):
            if c == lit[0]:
                for k, ch in enumerate(lit):
                    if self.i + k >= len(s):
                        self.err("unexpected end", len(s))
                    if s[self.i + k] != ch:
                        self.err("bad literal", self.i + k)
                self.i += len(lit)
                return val
        self.err("unexpected character")

    def obj(self):
        s = self.s
        self.i += 1
        d = {}
        self.ws()
        if self.i < len(s) and s[self.i] == "}":
            self.i += 1
            return d
        while True:
            self.ws()
            if self.i >= len(s):
                self.err("unexpected end")
            if s[self.i] != '"':
                self.err("expected string key")
            k = self.string()
            self.ws()
            if self.i >= len(s):
                self.err("unexpected end")
            if s[self.i] != ":":
                self.err("expected ':'")
            self.i += 1
            d[k] = self.value()
            self.ws()
            if self.i >= len(s):
                self.err("unexpected end")
            if s[self.i] == ",":
                self.i += 1
                continue
            if s[self.i] == "}":
                self.i += 1
                return d
            self.err("expected ',' or '}'")

    def arr(self):
        s = self.s
        self.i += 1
        a = []
        self.ws()
        if self.i < len(s) and s[self.i] == "]":
            self.i += 1
            return a
        while True:
            a.append(self.value())
            self.ws()
            if self.i >= len(s):
                self.err("unexpected end")
            if s[self.i] == ",":
                self.i += 1
                continue
            if s[self.i] == "]":
                self.i += 1
                return a
            self.err("expected ',' or ']'")

    def hex4(self, at):
        h = self.s[at:at + 4]
        if len(h) == 4 and all(c in HEX for c in h):
            return int(h, 16)
        return None

    def string(self):
        s = self.s
        n = len(s)
        self.i += 1
        out = []
        while True:
            if self.i >= n:
                self.err("unterminated string", n)
            c = s[self.i]
            if c == '"':
                self.i += 1
                return "".join(out)
            if c < " ":
                self.err("control character in string")
            if c != "\\":
                out.append(c)
                self.i += 1
                continue
            bs = self.i
            if bs + 1 >= n:
                self.err("unterminated string", n)
            e = s[bs + 1]
            if e in ESC:
                out.append(ESC[e])
                self.i += 2
            elif e == "u":
                if bs + 6 > n and all(ch in HEX for ch in s[bs + 2:]):
                    self.err("unterminated string", n)
                cp = self.hex4(bs + 2)
                if cp is None:
                    self.err("bad \\u escape", bs)
                if 0xD800 <= cp < 0xDC00:
                    nxt = bs + 6
                    if s[nxt:nxt + 2] != "\\u":
                        if nxt >= n:
                            self.err("unterminated string", n)
                        self.err("lone high surrogate", bs)
                    lo = self.hex4(nxt + 2)
                    if lo is None or not 0xDC00 <= lo < 0xE000:
                        self.err("bad surrogate pair", bs)
                    out.append(chr(0x10000 + ((cp - 0xD800) << 10) + (lo - 0xDC00)))
                    self.i = nxt + 6
                elif 0xDC00 <= cp < 0xE000:
                    self.err("lone low surrogate", bs)
                else:
                    out.append(chr(cp))
                    self.i = bs + 6
            else:
                self.err("bad escape", bs)

    def number(self):
        s = self.s
        n = len(s)
        st = self.i
        i = st
        if s[i] == "-":
            i += 1
        def digit(j):
            return j < n and s[j] in "0123456789"
        if i >= n:
            self.err("unexpected end", n)
        if not digit(i):
            self.err("bad number", i)
        if s[i] == "0":
            i += 1
        else:
            while digit(i):
                i += 1
        isf = False
        if i < n and s[i] == ".":
            isf = True
            i += 1
            if i >= n:
                self.err("unexpected end", n)
            if not digit(i):
                self.err("bad number", i)
            while digit(i):
                i += 1
        if i < n and s[i] in "eE":
            isf = True
            i += 1
            if i < n and s[i] in "+-":
                i += 1
            if i >= n:
                self.err("unexpected end", n)
            if not digit(i):
                self.err("bad number", i)
            while digit(i):
                i += 1
        self.i = i
        t = s[st:i]
        return float(t) if isf else int(t)


def parse(text):
    p = _P(text)
    v = p.value()
    p.ws()
    if p.i < len(text):
        p.err("extra data")
    return v
