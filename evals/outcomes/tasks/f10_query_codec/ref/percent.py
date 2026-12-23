"""Percent encoding for query strings (UTF-8).

decode(s) -> str
  "%XX" (two hex digits, either case) is one byte; the bytes of a run of
  escapes together must be valid UTF-8; '+' means a space. A '%' not followed by
  two hex digits ("%zz", "%4", a trailing "%") raises ValueError("bad escape");
  bytes that are not valid UTF-8 raise ValueError("bad utf-8"). Other
  characters (including non-ASCII ones written literally) pass through.
encode(s) -> str
  Every character except A-Z a-z 0-9 - . _ ~ becomes the %XX escapes (upper-case
  hex) of its UTF-8 bytes. A space is "%20", never '+'.
"""
HEX = "0123456789abcdefABCDEF"
SAFE = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~")


def decode(s):
    out = bytearray()
    i = 0
    while i < len(s):
        c = s[i]
        if c == "%":
            h = s[i + 1:i + 3]
            if len(h) < 2 or any(x not in HEX for x in h):
                raise ValueError("bad escape")
            out.append(int(h, 16))
            i += 3
        elif c == "+":
            out.append(32)
            i += 1
        else:
            out += c.encode("utf-8")
            i += 1
    try:
        return out.decode("utf-8")
    except UnicodeDecodeError:
        raise ValueError("bad utf-8") from None


def encode(s):
    return "".join(chr(b) if chr(b) in SAFE else "%%%02X" % b for b in s.encode("utf-8"))
