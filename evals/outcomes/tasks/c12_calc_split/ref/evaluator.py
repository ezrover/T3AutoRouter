from errors import CalcError


def _call(name, args):
    if name in ("min", "max"):
        if not args:
            raise CalcError(f"{name} needs at least one argument")
        return min(args) if name == "min" else max(args)
    if name == "abs":
        if len(args) != 1:
            raise CalcError("abs takes exactly one argument")
        return abs(args[0])
    raise CalcError(f"unknown function {name!r}")


def evaluate(tree, variables=None):
    variables = variables or {}

    def ev(node):
        kind = node[0]
        if kind == "num":
            return node[1]
        if kind == "var":
            if node[1] not in variables:
                raise CalcError(f"unknown variable {node[1]!r}")
            return variables[node[1]]
        if kind == "neg":
            return -ev(node[1])
        if kind == "call":
            return _call(node[1], [ev(a) for a in node[2]])
        _, op, l, r = node
        a, b = ev(l), ev(r)
        if op == "+":
            return a + b
        if op == "-":
            return a - b
        if op == "*":
            return a * b
        if op == "/":
            if b == 0:
                raise CalcError("division by zero")
            return a / b
        if op == "^":
            try:
                res = a ** b
            except ZeroDivisionError:
                raise CalcError("division by zero") from None
            except OverflowError:
                raise CalcError("overflow") from None
            if isinstance(res, complex):
                raise CalcError("result is not a real number")
            return res
        raise CalcError(f"bad operator {op!r}")

    return ev(tree)
