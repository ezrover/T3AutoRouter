from errors import CalcError


def parse(tokens):
    i = 0

    def peek():
        return tokens[i]

    def take():
        nonlocal i
        t = tokens[i]
        i += 1
        return t

    def expr():
        node = term()
        while peek() in (("op", "+"), ("op", "-")):
            op = take()[1]
            node = ("bin", op, node, term())
        return node

    def term():
        node = unary()
        while peek() in (("op", "*"), ("op", "/")):
            op = take()[1]
            node = ("bin", op, node, unary())
        return node

    def unary():
        if peek() == ("op", "-"):
            take()
            return ("neg", unary())
        return power()

    def power():
        base = primary()
        if peek() == ("op", "^"):
            take()
            return ("bin", "^", base, unary())
        return base

    def primary():
        kind, val = take()
        if kind == "num":
            return ("num", val)
        if kind == "name":
            if peek() == ("op", "("):
                take()
                args = []
                if peek() != ("op", ")"):
                    args.append(expr())
                    while peek() == ("op", ","):
                        take()
                        args.append(expr())
                if take() != ("op", ")"):
                    raise CalcError("expected ')'")
                return ("call", val, args)
            return ("var", val)
        if (kind, val) == ("op", "("):
            node = expr()
            if take() != ("op", ")"):
                raise CalcError("expected ')'")
            return node
        raise CalcError("unexpected token")

    tree = expr()
    if peek()[0] != "end":
        raise CalcError("unexpected trailing input")
    return tree
