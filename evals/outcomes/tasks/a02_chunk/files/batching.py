def chunk(items, size):
    """Split items into consecutive lists of length size (last may be shorter)."""
    if size < 1:
        raise ValueError("size must be >= 1")
    return [items[i:i + size] for i in range(0, len(items) - size + 1, size)]
