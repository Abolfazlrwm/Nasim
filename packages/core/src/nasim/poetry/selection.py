"""Deterministic-but-varied selection helpers (no ``random`` module).

Selection is a hash of a descriptive key (e.g. Jalali day + purpose +
optional user seed) mapped onto the dataset with rejection sampling, so
results are stable for the same key and unbiased for any dataset size.
"""

from __future__ import annotations

import hashlib


def stable_pick(key: str, count: int) -> int:
    """Return an index in ``[0, count)`` derived from ``key``.

    Same key → same index (deterministic per day/user); different keys
    spread uniformly. Uses rejection sampling to avoid modulo bias.
    """
    if count <= 0:
        raise ValueError("count must be positive")
    digest = hashlib.sha256(key.encode("utf-8")).digest()
    limit = (1 << 256) - ((1 << 256) % count)
    while int.from_bytes(digest, "big") >= limit:
        digest = hashlib.sha256(digest).digest()
    return int.from_bytes(digest, "big") % count
