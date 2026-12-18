import re


class CalcError(ValueError):
    pass


_TOKEN = re.compile(r"\s*(?:(\d+\.?\d*|\.\d+)|([A-Za-z_][A-Za-z_0-9]*)|(.))")


def evaluate(expr, variables=None):
    variables = variables or {}
    tokens = []
    pos = 0
    expr = expr.rstrip()
    while pos < len(expr):
        m = _TOKEN.match(expr, pos)
        num, name, op = m.groups()
        if num is not None:
            tokens.append(("num", float(num) if ("." in num) else int(num)))
        elif name is not None:
            tokens.append(("name", name))
        else:
            if op not in "+-*/()":
                raise CalcError(f"unexpected character {op!r}")
            tokens.append(("op", op))
        pos = m.end()
    tokens.append(("end", None))
    i = 0

    def peek():
        return tokens[i]

    def take():
        nonlocal i
        t = tokens[i]
        i += 1
        return t

    def expr_():
        v = term()
        while peek() in (("op", "+"), ("op", "-")):
            op = take()[1]
            r = term()
            v = v + r if op == "+" else v - r
        return v

    def term():
        v = unary()
        while peek() in (("op", "*"), ("op", "/")):
            op = take()[1]
            r = unary()
            if op == "*":
                v = v * r
            else:
                if r == 0:
                    raise CalcError("division by zero")
                v = v / r
        return v

    def unary():
        if peek() == ("op", "-"):
            take()
            return -unary()
        return primary()

    def primary():
        kind, val = take()
        if kind == "num":
            return val
        if kind == "name":
            if val not in variables:
                raise CalcError(f"unknown variable {val!r}")
            return variables[val]
        if (kind, val) == ("op", "("):
            v = expr_()
            if take() != ("op", ")"):
                raise CalcError("expected ')'")
            return v
        raise CalcError("unexpected token")

    result = expr_()
    if peek()[0] != "end":
        raise CalcError("unexpected trailing input")
    return result
