import math
import re


class CalcError(ValueError):
    pass


_TOKEN = re.compile(r"\s*(?:(\d+\.?\d*|\.\d+)|([A-Za-z_][A-Za-z0-9_]*)|(//|[-+*/%^(),]))")


def _tokenize(expr):
    toks = []
    pos = 0
    expr = expr.rstrip()
    while pos < len(expr):
        m = _TOKEN.match(expr, pos)
        if not m:
            raise CalcError("unexpected character at %d" % pos)
        if m.group(1) is not None:
            t = m.group(1)
            toks.append(("num", float(t) if "." in t else int(t)))
        elif m.group(2) is not None:
            toks.append(("id", m.group(2)))
        else:
            toks.append(("op", m.group(3)))
        pos = m.end()
    return toks


_FUNCS = {"min": (1, None), "max": (1, None), "abs": (1, 1), "sqrt": (1, 1)}


class _Parser:
    def __init__(self, toks, variables):
        self.t = toks
        self.i = 0
        self.vars = variables

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else (None, None)

    def eat(self):
        tok = self.peek()
        self.i += 1
        return tok

    def is_op(self, *ops):
        k, v = self.peek()
        return k == "op" and v in ops

    def parse(self):
        v = self.add()
        if self.i != len(self.t):
            raise CalcError("unexpected token")
        return v

    def add(self):
        v = self.mul()
        while self.is_op("+", "-"):
            op = self.eat()[1]
            r = self.mul()
            v = v + r if op == "+" else v - r
        return v

    def mul(self):
        v = self.unary()
        while self.is_op("*", "/", "//", "%"):
            op = self.eat()[1]
            r = self.unary()
            try:
                if op == "*":
                    v = v * r
                elif op == "/":
                    v = v / r
                elif op == "//":
                    v = v // r
                else:
                    v = v % r
            except ZeroDivisionError:
                raise CalcError("division by zero")
            except OverflowError:
                raise CalcError("overflow")
        return v

    def unary(self):
        if self.is_op("+", "-"):
            op = self.eat()[1]
            v = self.unary()
            return -v if op == "-" else v
        return self.power()

    def power(self):
        base = self.atom()
        if self.is_op("^"):
            self.eat()
            exp = self.unary()
            try:
                r = base ** exp
            except (ZeroDivisionError, OverflowError):
                raise CalcError("bad exponentiation")
            if isinstance(r, complex):
                raise CalcError("complex result")
            return r
        return base

    def atom(self):
        k, v = self.eat()
        if k == "num":
            return v
        if k == "op" and v == "(":
            r = self.add()
            if not self.is_op(")"):
                raise CalcError("expected )")
            self.eat()
            return r
        if k == "id":
            if self.is_op("("):
                if v not in _FUNCS:
                    raise CalcError("unknown function %s" % v)
                self.eat()
                args = [self.add()]
                while self.is_op(","):
                    self.eat()
                    args.append(self.add())
                if not self.is_op(")"):
                    raise CalcError("expected )")
                self.eat()
                lo, hi = _FUNCS[v]
                if len(args) < lo or (hi is not None and len(args) > hi):
                    raise CalcError("wrong argument count")
                if v == "min":
                    return min(args)
                if v == "max":
                    return max(args)
                if v == "abs":
                    return abs(args[0])
                if args[0] < 0:
                    raise CalcError("sqrt of negative")
                return math.sqrt(args[0])
            if v in _FUNCS and v not in self.vars:
                raise CalcError("function without call")
            if v not in self.vars:
                raise CalcError("unknown variable %s" % v)
            return self.vars[v]
        raise CalcError("unexpected token")


def evaluate(expr, variables=None):
    variables = variables or {}
    toks = _tokenize(expr)
    if not toks:
        raise CalcError("empty expression")
    try:
        return _Parser(toks, variables).parse()
    except OverflowError:
        raise CalcError("overflow")
