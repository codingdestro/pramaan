"""Claim verification and conflict detection."""

from .claims import (
    ClaimVerifier,
    Entailment,
    EntailmentResult,
    LlmEntailment,
    number_in_text,
    verify_claims,
)
from .conflicts import apply_conflicts

__all__ = [
    "ClaimVerifier",
    "Entailment",
    "EntailmentResult",
    "LlmEntailment",
    "apply_conflicts",
    "number_in_text",
    "verify_claims",
]
