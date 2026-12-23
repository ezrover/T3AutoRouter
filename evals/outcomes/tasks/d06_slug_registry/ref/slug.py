"""slugify(text, max_len=20) -> str

1. Unicode NFKD-normalise, then drop combining marks (accents).
2. Lower-case.
3. Every run of characters outside a-z0-9 becomes a single "-"; leading and
   trailing "-" are removed. So "Straße" -> "stra-e" and "Crème brûlée" ->
   "creme-brulee".
4. Cut to at most max_len characters, then remove any trailing "-".
5. If nothing is left, return "item".
"""
import re
import unicodedata


def slugify(text: str, max_len: int = 20) -> str:
    norm = unicodedata.normalize("NFKD", text)
    stripped = "".join(c for c in norm if not unicodedata.combining(c))
    s = re.sub(r"[^a-z0-9]+", "-", stripped.lower()).strip("-")
    s = s[:max_len].rstrip("-")
    return s or "item"
