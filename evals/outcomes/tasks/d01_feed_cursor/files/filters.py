def matches(item, tag=None, min_score=None) -> bool:
    """None means "no constraint"; min_score is inclusive."""
    if tag is not None and tag not in item.tags:
        return False
    if min_score is not None and item.score < min_score:
        return False
    return True
