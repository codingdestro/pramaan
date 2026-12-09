"""Injection defense and untrusted content handling."""

from .quarantine import QuarantinedFact, QuarantinedReader
from .scanner import ScanResult, normalize, scan
from .spotlight import SpotlitText, spotlight

__all__ = [
    "QuarantinedFact",
    "QuarantinedReader",
    "ScanResult",
    "SpotlitText",
    "normalize",
    "scan",
    "spotlight",
]
