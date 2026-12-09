"""Spotlighting untrusted text with delimiters."""

from dataclasses import dataclass
from secrets import token_hex


@dataclass(frozen=True)
class SpotlitText:
    delimiter: str
    text: str


def spotlight(text: str, *, delimiter: str | None = None) -> SpotlitText:
    marker = delimiter or f"UNTRUSTED_{token_hex(4)}"
    return SpotlitText(delimiter=marker, text=f"<{marker}>\n{text}\n</{marker}>")
