"""Base rate from historical outcomes."""

from collections.abc import Sequence


def compute_base_rate(outcomes: Sequence[bool]) -> tuple[float, int]:
    if not outcomes:
        return 0.5, 0
    return sum(1 for outcome in outcomes if outcome) / len(outcomes), len(outcomes)
