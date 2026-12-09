"""Claim verification and conflict detection."""

from .claims import (
    ClaimVerifier,
    Entailment,
    EntailmentResult,
    LlmEntailment,
    verify_claims,
)
from .conflicts import apply_conflicts

__all__ = [
    "ClaimVerifier",
    "Entailment",
    "EntailmentResult",
    "LlmEntailment",
    "apply_conflicts",
    "verify_claims",
]
