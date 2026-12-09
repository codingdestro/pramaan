"""Deterministic claim extraction."""

from pramaan.domain.models import Claim, Document
from pramaan.extraction.tables import extract_table_claims
from pramaan.extraction.xbrl import extract_xbrl_claims


def extract_claims(document: Document, run_id: str) -> tuple[Claim, ...]:
    if "contextRef" in document.text:
        return extract_xbrl_claims(document, run_id)
    return extract_table_claims(document, run_id)


__all__ = ["extract_claims"]
