"""Pipe and CSV table extraction."""

import re
from dataclasses import dataclass
from decimal import Decimal

from pramaan.domain.ids import passage_id
from pramaan.domain.models import Claim, Document, Passage
from pramaan.extraction.base import build_claim, normalize_metric, parse_decimal


@dataclass(frozen=True)
class TableRow:
    metric: str
    value: Decimal
    unit: str | None
    char_start: int
    char_end: int


def _pipe_rows(text: str) -> list[TableRow]:
    rows: list[TableRow] = []
    for match in re.finditer(r"^.*\|.*$", text, re.M):
        cells = [cell.strip() for cell in match.group(0).strip().strip("|").split("|")]
        if len(cells) < 2:
            continue
        if all(set(cell) <= set("-: ") for cell in cells):
            continue
        value = parse_decimal(cells[1])
        if value is None:
            continue
        rows.append(
            TableRow(
                metric=cells[0],
                value=value,
                unit=cells[2] if len(cells) > 2 else None,
                char_start=match.start(),
                char_end=match.end(),
            )
        )
    return rows


def _csv_rows(text: str) -> list[TableRow]:
    rows: list[TableRow] = []
    for match in re.finditer(r"^[^|\n]+,[^|\n]+$", text, re.M):
        cells = [cell.strip() for cell in match.group(0).split(",")]
        if len(cells) < 2:
            continue
        value = parse_decimal(cells[1])
        if value is None:
            continue
        rows.append(
            TableRow(
                metric=cells[0],
                value=value,
                unit=cells[2] if len(cells) > 2 else None,
                char_start=match.start(),
                char_end=match.end(),
            )
        )
    return rows


def extract_table_claims(document: Document, run_id: str) -> tuple[Claim, ...]:
    if not document.symbols:
        return ()
    rows = _pipe_rows(document.text) if "|" in document.text else _csv_rows(document.text)
    claims: list[Claim] = []
    for row in rows:
        text = document.text[row.char_start : row.char_end]
        if not text.strip():
            continue
        passage = Passage(
            id=passage_id(document.id, row.char_start, row.char_end),
            doc_id=document.id,
            char_start=row.char_start,
            char_end=row.char_end,
            text=text,
        )
        claims.append(
            build_claim(
                document=document,
                run_id=run_id,
                predicate=normalize_metric(row.metric),
                value=row.value,
                unit=row.unit,
                passage=passage,
            )
        )
    return tuple(claims)
