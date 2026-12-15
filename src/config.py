"""Shared settings for rating analysis."""

import os


def low_rating_threshold():
    raw = os.environ.get("LOW_RATING", "4.5")
    try:
        cutoff = float(raw)
    except ValueError:
        raise ValueError(f"LOW_RATING must be numeric, got {raw!r}") from None
    if not 1 < cutoff <= 5:
        raise ValueError(f"LOW_RATING must be greater than 1 and at most 5, got {raw!r}")
    return cutoff


LOW_RATING = low_rating_threshold()
