"""Deterministic identifiers for documents, passages, claims, quotes and runs."""

from datetime import datetime
from hashlib import sha256
from uuid import uuid4

from pramaan.domain.models import ClaimId, DocId, RunId


def _hex16(value: str) -> str:
    return sha256(value.encode("utf-8")).hexdigest()[:16]


def document_id(source: str, url: str | None, content_hash: str) -> DocId:
    payload = f"{source}{url or ''}{content_hash}"
    return f"doc_{_hex16(payload)}"


def passage_id(doc_id: str, char_start: int, char_end: int) -> str:
    return f"psg_{_hex16(f'{doc_id}{char_start}{char_end}')}"


def claim_id(run_id: str, doc_id: str, char_start: int, predicate: str) -> ClaimId:
    payload = f"{run_id}{doc_id}{char_start}{predicate}"
    return f"clm_{_hex16(payload)}"


def quote_id(symbol: str, source: str, as_of: datetime) -> str:
    payload = f"{symbol}{source}{as_of.isoformat()}"
    return f"qte_{_hex16(payload)}"


def new_run_id() -> RunId:
    return f"run_{uuid4().hex[:16]}"
