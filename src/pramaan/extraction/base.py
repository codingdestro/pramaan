"""Shared claim construction for deterministic extractors."""

from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Literal

from pramaan.domain.ids import claim_id
from pramaan.domain.models import Claim, Document, Passage, Verification


def normalize_metric(name: str) -> str:
    text = name.strip().lower()
    for char in ("%", "(", ")", ":", "-", "/", "."):
        text = text.replace(char, " ")
    return "_".join(text.split())


def parse_decimal(value: str) -> Decimal | None:
    cleaned = value.strip().replace(",", "").replace("₹", "").replace("$", "")
    if not cleaned:
        return None
    try:
        number = Decimal(cleaned)
    except InvalidOperation:
        return None
    return number if number.is_finite() else None


def build_claim(
    *,
    document: Document,
    run_id: str,
    predicate: str,
    value: Decimal | str,
    unit: str | None,
    passage: Passage,
    as_of: date | None = None,
    method: Literal["numeric", "span"] = "numeric",
) -> Claim:
    return Claim(
        id=claim_id(run_id, document.id, passage.char_start, predicate),
        subject=document.symbols[0],
        predicate=predicate,
        value=value,
        unit=unit,
        as_of=as_of or document.published_at.date(),
        tier=document.tier,
        passages=(passage,),
        status="supported",
        verification=Verification(
            method=method,
            score=1.0,
            checked_at=document.fetched_at,
        ),
    )
