import re
from functools import cmp_to_key

_ID = re.compile(r"^[0-9A-Za-z-]+$")

def _num(x):
    return x.isascii() and x.isdigit()

def _parse(v):
    if not isinstance(v, str):
        raise ValueError("not a string")
    main, _, build = v.partition("+")
    if "+" in v and not build:
        raise ValueError("empty build")
    if build:
        for p in build.split("."):
            if not p or not _ID.match(p):
                raise ValueError("bad build")
    core, dash, pre = main.partition("-")
    parts = core.split(".")
    if len(parts) != 3:
        raise ValueError("bad core")
    nums = []
    for p in parts:
        if not _num(p) or (len(p) > 1 and p[0] == "0"):
            raise ValueError("bad core part")
        nums.append(int(p))
    ids = []
    if dash:
        for p in pre.split("."):
            if not p or not _ID.match(p):
                raise ValueError("bad prerelease")
            if _num(p):
                if len(p) > 1 and p[0] == "0":
                    raise ValueError("leading zero")
                ids.append((0, int(p), ""))
            else:
                ids.append((1, 0, p))
    return tuple(nums), ids

def compare(a, b):
    ca, pa = _parse(a)
    cb, pb = _parse(b)
    if ca != cb:
        return -1 if ca < cb else 1
    if not pa and not pb:
        return 0
    if not pa:
        return 1
    if not pb:
        return -1
    if pa != pb:
        return -1 if pa < pb else 1
    return 0

def sort_versions(versions):
    return sorted(versions, key=cmp_to_key(compare))
