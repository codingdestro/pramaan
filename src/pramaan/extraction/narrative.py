"""Schema-bound narrative extraction with quote validation."""

import json
import re
from decimal import Decimal

from langchain_core.language_models import BaseChatModel

from pramaan.domain.ids import passage_id
from pramaan.domain.models import Claim, Document, Passage
from pramaan.extraction.base import build_claim, normalize_metric, parse_decimal

SYMBOL_PATTERN = re.compile(r"[A-Z0-9&.\-]+\.(NS|BO)")


def _parse_json(text: str) -> dict[str, object]:
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        return {}
    try:
        payload = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return {}
    return payload if isinstance(payload, dict) else {}


class NarrativeExtractor:
    def __init__(self, model: BaseChatModel) -> None:
        self._model = model

    def extract(self, document: Document, passage: Passage, run_id: str) -> tuple[Claim, ...]:
        if not document.symbols:
            return ()
        response = self._model.invoke(self._prompt(passage))
        facts = _parse_json(str(response.content)).get("facts")
        if not isinstance(facts, list):
            return ()
        claims: dict[str, Claim] = {}
        for fact in facts:
            claim = self._claim(document, passage, run_id, fact)
            if claim is not None:
                claims.setdefault(claim.id, claim)
        return tuple(claims.values())

    def _prompt(self, passage: Passage) -> str:
        return (
            "Extract facts from one passage of an Indian company filing. "
            "Return JSON only, with this shape: "
            '{"facts":[{"quote":"exact substring","predicate":"snake_case",'
            '"value":"number or text","unit":"unit or empty"}]}. '
            "The quote must be copied exactly from the passage. Do not infer. "
            "Skip anything not stated in the passage. Passage:\n"
            f"{passage.text}"
        )

    def _claim(
        self,
        document: Document,
        passage: Passage,
        run_id: str,
        fact: object,
    ) -> Claim | None:
        if not isinstance(fact, dict):
            return None
        quote = str(fact.get("quote", "")).strip()
        if not quote or quote not in passage.text:
            return None
        subject = document.symbols[0]
        if any(match.group(0) != subject for match in SYMBOL_PATTERN.finditer(quote)):
            return None
        predicate = normalize_metric(str(fact.get("predicate", "")))
        if not predicate:
            return None
        raw_value = str(fact.get("value", "")).strip()
        if not raw_value:
            return None
        number = parse_decimal(raw_value)
        value: Decimal | str = number if number is not None else raw_value
        unit_raw = fact.get("unit")
        unit = str(unit_raw).strip() if unit_raw else None
        offset = passage.text.find(quote)
        char_start = passage.char_start + offset
        char_end = char_start + len(quote)
        quote_passage = Passage(
            id=passage_id(document.id, char_start, char_end),
            doc_id=document.id,
            char_start=char_start,
            char_end=char_end,
            text=quote,
        )
        return build_claim(
            document=document,
            run_id=run_id,
            predicate=predicate,
            value=value,
            unit=unit,
            passage=quote_passage,
            method="span",
        )
