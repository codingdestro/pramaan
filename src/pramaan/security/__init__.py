"""Injection defense and untrusted content handling."""

from .coordination import (
    CoordinationCluster,
    CoordinationItem,
    detect_coordination,
    hamming,
    simhash,
)
from .quarantine import QuarantinedFact, QuarantinedReader
from .scanner import ScanResult, normalize, scan
from .spotlight import SpotlitText, spotlight

__all__ = [
    "CoordinationCluster",
    "CoordinationItem",
    "QuarantinedFact",
    "QuarantinedReader",
    "ScanResult",
    "SpotlitText",
    "detect_coordination",
    "hamming",
    "normalize",
    "scan",
    "simhash",
    "spotlight",
]
