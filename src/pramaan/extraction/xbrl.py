"""Minimal XBRL instance extraction."""

import contextlib
import re
from datetime import date
from xml.etree import ElementTree

from pramaan.domain.ids import passage_id
from pramaan.domain.models import Claim, Document, Passage
from pramaan.extraction.base import build_claim, parse_decimal


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _snake(name: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


def _context_dates(root: ElementTree.Element) -> dict[str, date]:
    dates: dict[str, date] = {}
    for element in root.iter():
        if _local(element.tag) != "context":
            continue
        context_id = element.attrib.get("id")
        if not context_id:
            continue
        for child in element.iter():
            if _local(child.tag) in {"endDate", "instant"} and child.text:
                with contextlib.suppress(ValueError):
                    dates[context_id] = date.fromisoformat(child.text.strip())
                break
    return dates


def extract_xbrl_claims(document: Document, run_id: str) -> tuple[Claim, ...]:
    if not document.symbols:
        return ()
    try:
        root = ElementTree.fromstring(document.text)
    except ElementTree.ParseError:
        return ()
    dates = _context_dates(root)
    claims: list[Claim] = []
    for element in root.iter():
        context_ref = element.attrib.get("contextRef")
        if not context_ref or not element.text:
            continue
        value_text = element.text.strip()
        value = parse_decimal(value_text)
        if value is None:
            continue
        start = document.text.find(value_text)
        if start < 0:
            continue
        end = start + len(value_text)
        passage = Passage(
            id=passage_id(document.id, start, end),
            doc_id=document.id,
            char_start=start,
            char_end=end,
            text=document.text[start:end],
        )
        claims.append(
            build_claim(
                document=document,
                run_id=run_id,
                predicate=_snake(_local(element.tag)),
                value=value,
                unit=element.attrib.get("unitRef"),
                passage=passage,
                as_of=dates.get(context_ref),
            )
        )
    return tuple(claims)
