"""Opaque cursors for the feed. A cursor is URL-safe text."""
import base64


def encode(item) -> str:
    raw = f"{item.score}:{item.id}".encode()
    # '=' padding is not wanted in URLs
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def decode(cursor: str):
    """Return (score, id) of the item that ended the previous page."""
    pad = "=" * (-len(cursor) % 4)
    raw = base64.urlsafe_b64decode((cursor + pad).encode()).decode()
    score, item_id = raw.split(":")
    return int(score), int(item_id)
