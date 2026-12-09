"""SimHash coordination and near-duplicate detection."""

import re
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256


@dataclass(frozen=True)
class CoordinationItem:
    id: str
    source: str
    published_at: datetime
    text: str


@dataclass(frozen=True)
class CoordinationCluster:
    item_ids: tuple[str, ...]
    sources: tuple[str, ...]


def _shingles(text: str) -> list[str]:
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    if not tokens:
        return []
    return [" ".join(tokens[i : i + 3]) for i in range(max(1, len(tokens) - 2))]


def simhash(text: str) -> int:
    shingles = _shingles(text)
    if not shingles:
        return 0
    weights: dict[int, int] = {}
    for shingle in shingles:
        digest = sha256(shingle.encode("utf-8")).digest()
        value = int.from_bytes(digest[:8], "big")
        weights[value] = weights.get(value, 0) + 1
    vector = [0] * 64
    for value, weight in weights.items():
        for bit in range(64):
            vector[bit] += weight if (value >> bit) & 1 else -weight
    result = 0
    for bit in range(64):
        if vector[bit] > 0:
            result |= 1 << bit
    return result


def hamming(left: int, right: int) -> int:
    return (left ^ right).bit_count()


def detect_coordination(
    items: list[CoordinationItem],
    *,
    threshold: int = 3,
    window_hours: float = 24,
    min_items: int = 3,
    min_sources: int = 2,
) -> tuple[CoordinationCluster, ...]:
    if len(items) < min_items:
        return ()
    hashes = {item.id: simhash(item.text) for item in items}
    parent = {item.id: item.id for item in items}

    def find(value: str) -> str:
        while parent[value] != value:
            parent[value] = parent[parent[value]]
            value = parent[value]
        return value

    def union(left: str, right: str) -> None:
        left_root = find(left)
        right_root = find(right)
        if left_root != right_root:
            parent[right_root] = left_root

    for index, left in enumerate(items):
        for right in items[index + 1 :]:
            if hamming(hashes[left.id], hashes[right.id]) <= threshold:
                union(left.id, right.id)

    groups: dict[str, list[CoordinationItem]] = {}
    for item in items:
        groups.setdefault(find(item.id), []).append(item)

    clusters: list[CoordinationCluster] = []
    for group in groups.values():
        if len(group) < min_items:
            continue
        sources = {item.source for item in group}
        if len(sources) < min_sources:
            continue
        times = [item.published_at for item in group]
        span = max(times) - min(times)
        if span.total_seconds() > window_hours * 3600:
            continue
        clusters.append(
            CoordinationCluster(
                item_ids=tuple(sorted(item.id for item in group)),
                sources=tuple(sorted(sources)),
            )
        )
    return tuple(clusters)
