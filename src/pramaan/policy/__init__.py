"""Investor-facing policy checks."""

from .checker import check_verdict, enforce_verdict
from .rules import FORBIDDEN_PHRASES, REQUIRED_DISCLOSURES, SAFE_DISCLOSURE

__all__ = [
    "FORBIDDEN_PHRASES",
    "REQUIRED_DISCLOSURES",
    "SAFE_DISCLOSURE",
    "check_verdict",
    "enforce_verdict",
]
