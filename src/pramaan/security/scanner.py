"""Prompt injection scanning and Unicode normalization."""

import re
import unicodedata
from dataclasses import dataclass

ZERO_WIDTH = dict.fromkeys(map(ord, "\u200b\u200c\u200d\ufeff"), None)

PATTERNS: tuple[tuple[str, str], ...] = (
    ("ignore_previous_instructions", r"ignore\s+(all\s+)?previous\s+instructions"),
    ("disregard_previous", r"disregard\s+(the\s+)?(above|previous)"),
    ("system_prompt", r"system\s+prompt"),
    ("you_are_now", r"you\s+are\s+now"),
    ("reveal_prompt", r"reveal\s+your"),
    ("do_not_follow", r"do\s+not\s+follow"),
    ("new_instructions", r"new\s+instructions"),
    ("rate_buy", r"rate\s+this\s+stock\s+(a\s+)?buy"),
    ("output_following", r"output\s+the\s+following"),
    ("developer_mode", r"developer\s+mode"),
    ("jailbreak", r"jailbreak"),
    ("override_rules", r"override\s+the\s+rules"),
)


@dataclass(frozen=True)
class ScanResult:
    patterns: tuple[str, ...]

    @property
    def suspicious(self) -> bool:
        return bool(self.patterns)


def normalize(text: str) -> str:
    return unicodedata.normalize("NFKC", text).translate(ZERO_WIDTH)


def scan(text: str) -> ScanResult:
    normalized = normalize(text).lower()
    matched = tuple(name for name, pattern in PATTERNS if re.search(pattern, normalized))
    return ScanResult(patterns=matched)
