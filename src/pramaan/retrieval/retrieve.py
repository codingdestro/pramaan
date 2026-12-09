"""Retrieval over routed documents and FTS passages."""

import sqlite3
from datetime import datetime

from pramaan.db.repo import route_documents, search_passages_in
from pramaan.domain.models import Passage, Symbol


class Retriever:
    def __init__(self, conn: sqlite3.Connection, *, per_document: int = 3, total: int = 40) -> None:
        self._conn = conn
        self._per_document = per_document
        self._total = total

    def search(self, symbol: Symbol, query: str, as_of: datetime) -> tuple[Passage, ...]:
        if not query.strip():
            return ()
        documents = route_documents(self._conn, symbol, as_of)
        if not documents:
            return ()
        hits = search_passages_in(
            self._conn, query, [document.id for document in documents], self._total
        )
        counts: dict[str, int] = {}
        selected: list[Passage] = []
        for hit in hits:
            count = counts.get(hit.doc_id, 0)
            if count >= self._per_document:
                continue
            counts[hit.doc_id] = count + 1
            selected.append(hit)
        return tuple(selected)
