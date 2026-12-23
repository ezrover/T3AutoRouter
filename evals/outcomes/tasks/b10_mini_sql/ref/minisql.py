import re


class SQLError(Exception):
    pass


KEYWORDS = {"SELECT", "DISTINCT", "FROM", "WHERE", "GROUP", "BY", "HAVING", "ORDER", "ASC", "DESC", "LIMIT",
            "OFFSET", "AS", "AND", "OR", "NOT", "IS", "NULL", "IN", "BETWEEN", "LIKE", "TRUE", "FALSE"}
AGGS = {"COUNT", "SUM", "AVG", "MIN", "MAX"}
TOK = re.compile(r"\s*(?:(\d+\.\d+|\d+)|('(?:[^']|'')*')|([A-Za-z_][A-Za-z_0-9]*)|(<=|>=|<>|!=|[=<>+\-*/(),]))")


def tokenize(sql):
    toks = []
    pos = 0
    n = len(sql)
    while True:
        m = re.compile(r"\s*").match(sql, pos)
        pos = m.end()
        if pos >= n:
            break
        m = TOK.match(sql, pos)
        if not m:
            raise SQLError("bad character at %d" % pos)
        start = m.start() + (len(m.group(0)) - len(m.group(0).lstrip()))
        if m.group(1):
            t = ("num", float(m.group(1)) if "." in m.group(1) else int(m.group(1)))
        elif m.group(2):
            t = ("str", m.group(2)[1:-1].replace("''", "'"))
        elif m.group(3):
            w = m.group(3)
            t = ("kw", w.upper()) if w.upper() in KEYWORDS else ("agg", w.upper()) if w.upper() in AGGS else ("id", w)
        else:
            t = ("op", m.group(4))
        toks.append((t[0], t[1], start, m.end()))
        pos = m.end()
    return toks


class Parser:
    def __init__(self, sql):
        self.sql = sql
        self.t = tokenize(sql)
        self.i = 0

    def peek(self, k=0):
        j = self.i + k
        return self.t[j] if j < len(self.t) else (None, None, len(self.sql), len(self.sql))

    def at_kw(self, *w):
        t = self.peek()
        return t[0] == "kw" and t[1] in w

    def at_op(self, *w):
        t = self.peek()
        return t[0] == "op" and t[1] in w

    def take(self):
        t = self.peek()
        if t[0] is None:
            raise SQLError("unexpected end")
        self.i += 1
        return t

    def kw(self, w):
        if not self.at_kw(w):
            raise SQLError("expected " + w)
        return self.take()

    def op(self, w):
        if not self.at_op(w):
            raise SQLError("expected " + w)
        return self.take()

    # expression parsing -> tuples
    def expr(self):
        return self.or_()

    def or_(self):
        l = self.and_()
        while self.at_kw("OR"):
            self.take()
            l = ("or", l, self.and_())
        return l

    def and_(self):
        l = self.not_()
        while self.at_kw("AND"):
            self.take()
            l = ("and", l, self.not_())
        return l

    def not_(self):
        if self.at_kw("NOT"):
            self.take()
            return ("not", self.not_())
        return self.cmp()

    def cmp(self):
        l = self.add()
        while True:
            if self.at_op("=", "!=", "<>", "<", "<=", ">", ">="):
                op = self.take()[1]
                l = ("cmp", "!=" if op == "<>" else op, l, self.add())
            elif self.at_kw("IS"):
                self.take()
                neg = False
                if self.at_kw("NOT"):
                    self.take()
                    neg = True
                self.kw("NULL")
                l = ("isnull", l, neg)
            else:
                neg = False
                if self.at_kw("NOT") and self.peek(1)[0] == "kw" and self.peek(1)[1] in ("IN", "BETWEEN", "LIKE"):
                    self.take()
                    neg = True
                if self.at_kw("IN"):
                    self.take()
                    self.op("(")
                    items = [self.expr()]
                    while self.at_op(","):
                        self.take()
                        items.append(self.expr())
                    self.op(")")
                    l = ("in", l, items, neg)
                elif self.at_kw("BETWEEN"):
                    self.take()
                    a = self.add()
                    self.kw("AND")
                    b = self.add()
                    l = ("between", l, a, b, neg)
                elif self.at_kw("LIKE"):
                    self.take()
                    l = ("like", l, self.add(), neg)
                else:
                    return l

    def add(self):
        l = self.mul()
        while self.at_op("+", "-"):
            op = self.take()[1]
            l = ("arith", op, l, self.mul())
        return l

    def mul(self):
        l = self.unary()
        while self.at_op("*", "/"):
            op = self.take()[1]
            l = ("arith", op, l, self.unary())
        return l

    def unary(self):
        if self.at_op("-"):
            self.take()
            return ("neg", self.unary())
        return self.atom()

    def atom(self):
        t = self.take()
        k, v = t[0], t[1]
        if k in ("num", "str"):
            return ("lit", v)
        if k == "kw" and v in ("NULL", "TRUE", "FALSE"):
            return ("lit", None if v == "NULL" else v == "TRUE")
        if k == "id":
            return ("col", v)
        if k == "agg":
            self.op("(")
            if v == "COUNT" and self.at_op("*"):
                self.take()
                self.op(")")
                return ("agg", "COUNT", None)
            e = self.expr()
            self.op(")")
            return ("agg", v, e)
        if k == "op" and v == "(":
            e = self.expr()
            self.op(")")
            return e
        raise SQLError("unexpected token %r" % (v,))


def has_agg(e):
    if not isinstance(e, tuple):
        return False
    if e[0] == "agg":
        return True
    return any(has_agg(x) if isinstance(x, tuple) else (any(has_agg(y) for y in x) if isinstance(x, list) else False)
               for x in e[1:])


def cols_outside_agg(e, out):
    if not isinstance(e, tuple):
        return
    if e[0] == "agg":
        return
    if e[0] == "col":
        out.add(e[1])
        return
    for x in e[1:]:
        if isinstance(x, tuple):
            cols_outside_agg(x, out)
        elif isinstance(x, list):
            for y in x:
                cols_outside_agg(y, out)


def all_cols(e, out):
    if not isinstance(e, tuple):
        return
    if e[0] == "col":
        out.add(e[1])
        return
    for x in e[1:]:
        if isinstance(x, tuple):
            all_cols(x, out)
        elif isinstance(x, list):
            for y in x:
                all_cols(y, out)


def like_re(p):
    return re.compile("".join(".*" if c == "%" else "." if c == "_" else re.escape(c) for c in p) + r"\Z", re.S)


def is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def compare(op, a, b):
    if a is None or b is None:
        return None
    if isinstance(a, str) != isinstance(b, str):
        raise SQLError("cannot compare string with non-string")
    if op == "=":
        return a == b
    if op == "!=":
        return a != b
    if op == "<":
        return a < b
    if op == "<=":
        return a <= b
    if op == ">":
        return a > b
    return a >= b


def and3(a, b):
    if a is False or b is False:
        return False
    if a is None or b is None:
        return None
    return True


def or3(a, b):
    if a is True or b is True:
        return True
    if a is None or b is None:
        return None
    return False


def not3(a):
    return None if a is None else not a


def ev(e, row, grp=None):
    """grp: list of rows when evaluating in aggregate context."""
    k = e[0]
    if k == "lit":
        return e[1]
    if k == "col":
        return row.get(e[1])
    if k == "agg":
        return agg(e, grp)
    if k == "neg":
        v = ev(e[1], row, grp)
        return None if v is None else -v
    if k == "arith":
        a, b = ev(e[2], row, grp), ev(e[3], row, grp)
        if a is None or b is None:
            return None
        if isinstance(a, str) or isinstance(b, str):
            raise SQLError("arithmetic on string")
        if e[1] == "+":
            return a + b
        if e[1] == "-":
            return a - b
        if e[1] == "*":
            return a * b
        if b == 0:
            raise SQLError("division by zero")
        return a / b
    if k == "cmp":
        return compare(e[1], ev(e[2], row, grp), ev(e[3], row, grp))
    if k == "and":
        a = ev(e[1], row, grp)
        if a is False:
            return False
        return and3(a, ev(e[2], row, grp))
    if k == "or":
        a = ev(e[1], row, grp)
        if a is True:
            return True
        return or3(a, ev(e[2], row, grp))
    if k == "not":
        return not3(ev(e[1], row, grp))
    if k == "isnull":
        v = ev(e[1], row, grp)
        return (v is not None) if e[2] else (v is None)
    if k == "in":
        v = ev(e[1], row, grp)
        res = False
        for it in e[2]:
            r = compare("=", v, ev(it, row, grp))
            res = or3(res, r)
        return not3(res) if e[3] else res
    if k == "between":
        v, a, b = ev(e[1], row, grp), ev(e[2], row, grp), ev(e[3], row, grp)
        r = and3(compare(">=", v, a), compare("<=", v, b))
        return not3(r) if e[4] else r
    if k == "like":
        v, p = ev(e[1], row, grp), ev(e[2], row, grp)
        if v is None or p is None:
            return None
        if not isinstance(v, str) or not isinstance(p, str):
            raise SQLError("LIKE needs strings")
        r = like_re(p).match(v) is not None
        return not r if e[3] else r
    raise SQLError("bad expression")


def agg(e, grp):
    fn, arg = e[1], e[2]
    if arg is None:
        return len(grp)
    vals = [v for v in (ev(arg, r) for r in grp) if v is not None]
    if fn == "COUNT":
        return len(vals)
    if not vals:
        return None
    if fn == "SUM":
        return sum(vals)
    if fn == "AVG":
        return sum(vals) / len(vals)
    if any(isinstance(v, str) for v in vals) and not all(isinstance(v, str) for v in vals):
        raise SQLError("mixed types")
    return min(vals) if fn == "MIN" else max(vals)


def keyfn(v):
    return (0, 0) if v is None else (1, v)


def query(sql, tables):
    p = Parser(sql)
    p.kw("SELECT")
    distinct = False
    if p.at_kw("DISTINCT"):
        p.take()
        distinct = True
    items = []  # (expr or "*", name)
    while True:
        if p.at_op("*"):
            p.take()
            items.append(("*", None))
        else:
            first = p.i
            e = p.expr()
            last = p.t[p.i - 1]
            text = sql[p.t[first][2]:last[3]]
            name = e[1] if e[0] == "col" else text
            if p.at_kw("AS"):
                p.take()
                a = p.take()
                if a[0] != "id":
                    raise SQLError("bad alias")
                name = a[1]
            items.append((e, name))
        if p.at_op(","):
            p.take()
            continue
        break
    p.kw("FROM")
    tn = p.take()
    if tn[0] != "id":
        raise SQLError("bad table")
    where = having = None
    group = []
    order = []
    limit = offset = None
    if p.at_kw("WHERE"):
        p.take()
        where = p.expr()
    if p.at_kw("GROUP"):
        p.take()
        p.kw("BY")
        while True:
            t = p.take()
            if t[0] != "id":
                raise SQLError("GROUP BY needs columns")
            group.append(t[1])
            if p.at_op(","):
                p.take()
                continue
            break
    if p.at_kw("HAVING"):
        p.take()
        having = p.expr()
    if p.at_kw("ORDER"):
        p.take()
        p.kw("BY")
        while True:
            e = p.expr()
            desc = False
            if p.at_kw("ASC"):
                p.take()
            elif p.at_kw("DESC"):
                p.take()
                desc = True
            order.append((e, desc))
            if p.at_op(","):
                p.take()
                continue
            break
    if p.at_kw("LIMIT"):
        p.take()
        t = p.take()
        if t[0] != "num" or not isinstance(t[1], int):
            raise SQLError("bad LIMIT")
        limit = t[1]
        if p.at_kw("OFFSET"):
            p.take()
            t = p.take()
            if t[0] != "num" or not isinstance(t[1], int):
                raise SQLError("bad OFFSET")
            offset = t[1]
    if p.peek()[0] is not None:
        raise SQLError("trailing input")

    if tn[1] not in tables:
        raise SQLError("unknown table")
    rows = tables[tn[1]]
    known = set()
    for r in rows:
        known.update(r.keys())

    def check_cols(e):
        cs = set()
        all_cols(e, cs)
        if rows and not cs <= known:
            raise SQLError("unknown column")

    alias_names = {nm for ex, nm in items if ex != "*"}
    star_cols = list(rows[0].keys()) if rows else []
    exprs = [ex for ex, _ in items if ex != "*"]
    for ex in exprs + ([where] if where else []) + ([having] if having else []):
        check_cols(ex)
    for e, _ in order:
        cs = set()
        all_cols(e, cs)
        if rows and not (cs <= known or e[0] == "col" and e[1] in alias_names):
            if not (cs - alias_names) <= known:
                raise SQLError("unknown column")
    for g in group:
        if rows and g not in known:
            raise SQLError("unknown column")
    if where is not None and has_agg(where):
        raise SQLError("aggregate in WHERE")
    grouped = bool(group) or any(has_agg(x) for x in exprs) or (having is not None and has_agg(having)) \
        or any(has_agg(e) for e, _ in order)
    if grouped and any(ex == "*" for ex, _ in items):
        raise SQLError("* with aggregates")
    if grouped:
        for ex in exprs + ([having] if having else []):
            cs = set()
            cols_outside_agg(ex, cs)
            if not cs <= set(group):
                raise SQLError("column not in GROUP BY")
        for e, _ in order:
            cs = set()
            cols_outside_agg(e, cs)
            if not (cs <= set(group) or (e[0] == "col" and e[1] in alias_names)):
                raise SQLError("column not in GROUP BY")

    if where is not None:
        rows = [r for r in rows if ev(where, r) is True]

    out = []  # (outrow, ctx) where ctx is (row, grp)
    if grouped:
        groups = {}
        for r in rows:
            groups.setdefault(tuple(r.get(g) for g in group), []).append(r)
        if not group and not groups:
            groups[()] = []
        gl = list(groups.values())
        ctxs = [(g[0] if g else {}, g) for g in gl]
    else:
        ctxs = [(r, None) for r in rows]
    if having is not None:
        if not grouped:
            raise SQLError("HAVING without grouping")
        ctxs = [c for c in ctxs if ev(having, c[0], c[1]) is True]
    result = []
    for row, grp in ctxs:
        o = {}
        for ex, nm in items:
            if ex == "*":
                for c in star_cols:
                    o[c] = row.get(c)
            else:
                o[nm] = ev(ex, row, grp)
        result.append((o, row, grp))
    if distinct:
        seen = []
        keep = []
        for t in result:
            key = list(t[0].items())
            if key in seen:
                continue
            seen.append(key)
            keep.append(t)
        result = keep
    if order:
        def okey(t, e):
            o, row, grp = t
            if e[0] == "col" and e[1] in o and e[1] in alias_names:
                return o[e[1]]
            return ev(e, row, grp)
        for e, desc in reversed(order):
            result.sort(key=lambda t: keyfn(okey(t, e)), reverse=desc)
    res = [t[0] for t in result]
    if offset:
        res = res[offset:]
    if limit is not None:
        res = res[:limit]
    return res
