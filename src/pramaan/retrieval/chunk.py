"""Word-window chunking with exact character offsets."""

import re

from pramaan.domain.ids import passage_id
from pramaan.domain.models import Document, Passage


def chunk_document(
    document: Document, *, max_words: int = 600, overlap: float = 0.15
) -> tuple[Passage, ...]:
    if max_words <= 0:
        raise ValueError("max_words must be positive")
    if not 0 <= overlap < 1:
        raise ValueError("overlap must be in [0, 1)")

    matches = list(re.finditer(r"\S+", document.text))
    if not matches:
        return ()

    step = max(1, max_words - int(max_words * overlap))
    passages: list[Passage] = []
    start = 0
    while start < len(matches):
        end = min(start + max_words, len(matches))
        char_start = matches[start].start()
        char_end = matches[end - 1].end()
        passages.append(
            Passage(
                id=passage_id(document.id, char_start, char_end),
                doc_id=document.id,
                char_start=char_start,
                char_end=char_end,
                text=document.text[char_start:char_end],
            )
        )
        if end == len(matches):
            break
        start += step
    return tuple(passages)
