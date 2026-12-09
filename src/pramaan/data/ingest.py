"""Ingest orchestration across providers."""

import sqlite3
from collections.abc import Sequence
from datetime import datetime

from pydantic import Field

from pramaan.data.providers.base import Provider
from pramaan.db.repo import upsert_document, upsert_passage, upsert_quote
from pramaan.domain.ids import quote_id
from pramaan.domain.models import Contract, DocId, Document, Quote, Symbol
from pramaan.retrieval.chunk import chunk_document


class IngestSummary(Contract):
    documents: int = Field(ge=0)
    document_ids: tuple[DocId, ...] = ()
    quotes: int = Field(ge=0)
    stale: bool
    errors: tuple[str, ...]
    sources: tuple[str, ...]


class IngestService:
    def __init__(self, conn: sqlite3.Connection, providers: Sequence[Provider]) -> None:
        self._conn = conn
        self._providers = tuple(providers)

    def ingest(self, symbol: Symbol, as_of: datetime) -> IngestSummary:
        documents: dict[str, Document] = {}
        quotes: dict[str, Quote] = {}
        errors: list[str] = []
        sources: list[str] = []
        stale = False

        for provider in self._providers:
            sources.append(provider.name)
            try:
                result = provider.fetch(symbol, as_of)
            except Exception as exc:
                errors.append(f"{provider.name}: {exc}")
                continue
            stale = stale or result.stale
            if result.error:
                errors.append(f"{provider.name}: {result.error}")
            for document in result.documents:
                documents.setdefault(document.id, document)
            for quote in result.quotes:
                key = quote_id(quote.symbol, quote.source, quote.as_of)
                quotes.setdefault(key, quote)

        for document in documents.values():
            upsert_document(self._conn, document)
            for passage in chunk_document(document):
                upsert_passage(self._conn, passage)
        for quote in quotes.values():
            upsert_quote(self._conn, quote)

        return IngestSummary(
            documents=len(documents),
            document_ids=tuple(documents),
            quotes=len(quotes),
            stale=stale,
            errors=tuple(errors),
            sources=tuple(sources),
        )
