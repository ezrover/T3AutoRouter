_DIGIT = set("0123456789")
_WORD = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_")
_SPACE = set(" \t\n\r\f\v")


def _class_pred(ch):
    base = {"d": _DIGIT, "w": _WORD, "s": _SPACE}[ch.lower()]
    if ch.islower():
        return lambda c: c in base
    return lambda c: c not in base


class _Parser:
    def __init__(self, p):
        self.p = p
        self.i = 0

    def peek(self):
        return self.p[self.i] if self.i < len(self.p) else None

    def parse(self):
        node = self.alt()
        if self.peek() is not None:
            raise ValueError("unbalanced )")
        return node

    def alt(self):
        alts = [self.cat()]
        while self.peek() == "|":
            self.i += 1
            alts.append(self.cat())
        return alts[0] if len(alts) == 1 else ("alt", alts)

    def cat(self):
        items = []
        while self.peek() is not None and self.peek() not in "|)":
            items.append(self.quant())
        return ("cat", items)

    def try_braces(self):
        p, i = self.p, self.i
        if p[i] != "{":
            return None
        j = i + 1
        k = j
        while k < len(p) and p[k].isdigit() and p[k].isascii():
            k += 1
        if k == j:
            return None
        lo = int(p[j:k])
        if k < len(p) and p[k] == "}":
            self.i = k + 1
            return lo, lo
        if k < len(p) and p[k] == ",":
            k += 1
            j2 = k
            while k < len(p) and p[k].isdigit() and p[k].isascii():
                k += 1
            if k < len(p) and p[k] == "}":
                self.i = k + 1
                hi = int(p[j2:k]) if k > j2 else None
                if hi is not None and hi < lo:
                    raise ValueError("bad range")
                return lo, hi
        return None

    def quant(self):
        c = self.peek()
        if c in ("*", "+", "?"):
            raise ValueError("nothing to repeat")
        if c == "{" and self._brace_valid():
            raise ValueError("nothing to repeat")
        node = self.atom()
        while True:
            c = self.peek()
            if c == "*":
                self.i += 1
                lo, hi = 0, None
            elif c == "+":
                self.i += 1
                lo, hi = 1, None
            elif c == "?":
                self.i += 1
                lo, hi = 0, 1
            elif c == "{":
                r = self.try_braces()
                if r is None:
                    return node
                lo, hi = r
            else:
                return node
            greedy = True
            if self.peek() == "?":
                self.i += 1
                greedy = False
            node = ("rep", node, lo, hi, greedy)
            c = self.peek()
            if c in ("*", "+", "?") or (c == "{" and self._brace_valid()):
                raise ValueError("multiple repeat")

    def _brace_valid(self):
        save = self.i
        try:
            return self.try_braces() is not None
        except ValueError:
            return True
        finally:
            self.i = save

    def escape(self):
        self.i += 1
        c = self.peek()
        if c is None:
            raise ValueError("trailing backslash")
        self.i += 1
        if c in "dDwWsS":
            return _class_pred(c)
        if c == "n":
            return "\n"
        if c == "t":
            return "\t"
        if c.isalnum():
            raise ValueError("bad escape")
        return c

    def atom(self):
        c = self.peek()
        if c == "(":
            self.i += 1
            node = self.alt()
            if self.peek() != ")":
                raise ValueError("unbalanced (")
            self.i += 1
            return node
        if c == ".":
            self.i += 1
            return ("pred", lambda ch: ch != "\n")
        if c == "^":
            self.i += 1
            return ("bol",)
        if c == "$":
            self.i += 1
            return ("eol",)
        if c == "[":
            return self.charclass()
        if c == "\\":
            e = self.escape()
            if callable(e):
                return ("pred", e)
            return ("lit", e)
        self.i += 1
        return ("lit", c)

    def charclass(self):
        self.i += 1
        neg = False
        if self.peek() == "^":
            neg = True
            self.i += 1
        singles = set()
        ranges = []
        preds = []
        first = True
        while True:
            c = self.peek()
            if c is None:
                raise ValueError("unterminated class")
            if c == "]" and not first:
                self.i += 1
                break
            if c == "]" and first:
                raise ValueError("unterminated class")
            first = False
            if c == "\\":
                e = self.escape()
                if callable(e):
                    preds.append(e)
                    continue
                lo = e
            else:
                self.i += 1
                lo = c
            if (self.peek() == "-" and self.i + 1 < len(self.p)
                    and self.p[self.i + 1] != "]"):
                self.i += 1
                c2 = self.peek()
                if c2 == "\\":
                    hi = self.escape()
                    if callable(hi):
                        raise ValueError("bad range")
                else:
                    self.i += 1
                    hi = c2
                if hi < lo:
                    raise ValueError("bad range")
                ranges.append((lo, hi))
            else:
                singles.add(lo)

        def pred(ch):
            r = (ch in singles or any(a <= ch <= b for a, b in ranges)
                 or any(f(ch) for f in preds))
            return r != neg
        return ("pred", pred)


class Pattern:
    def __init__(self, pattern):
        self.root = _Parser(pattern).parse()

    def _m(self, node, s, i, k):
        kind = node[0]
        if kind == "lit":
            return k(i + 1) if i < len(s) and s[i] == node[1] else None
        if kind == "pred":
            return k(i + 1) if i < len(s) and node[1](s[i]) else None
        if kind == "bol":
            return k(i) if i == 0 else None
        if kind == "eol":
            return k(i) if i == len(s) else None
        if kind == "cat":
            items = node[1]

            def go(idx, j):
                if idx == len(items):
                    return k(j)
                return self._m(items[idx], s, j, lambda j2: go(idx + 1, j2))
            return go(0, i)
        if kind == "alt":
            for a in node[1]:
                r = self._m(a, s, i, k)
                if r is not None:
                    return r
            return None
        if kind == "rep":
            _, sub, lo, hi, greedy = node

            def loop(count, j):
                def more():
                    if hi is not None and count >= hi:
                        return None

                    def after(j2):
                        if j2 == j and count >= lo:
                            return None
                        return loop(count + 1, j2)
                    return self._m(sub, s, j, after)

                def stop():
                    return k(j) if count >= lo else None
                if greedy:
                    r = more()
                    return r if r is not None else stop()
                r = stop()
                return r if r is not None else more()
            return loop(0, i)
        raise AssertionError(kind)

    def _at(self, s, start, full):
        n = len(s)
        end = self._m(self.root, s, start, (lambda j: j if j == n else None) if full else (lambda j: j))
        return None if end is None else (start, end)

    def search(self, text):
        for st in range(len(text) + 1):
            r = self._at(text, st, False)
            if r:
                return r
        return None

    def match(self, text):
        return self._at(text, 0, False)

    def fullmatch(self, text):
        return self._at(text, 0, True)


def compile(pattern):
    return Pattern(pattern)
