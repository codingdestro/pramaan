"""SQLite storage. One file, no service."""

from .repo import (
    append_event,
    connect,
    count_documents,
    create_run,
    get_claim,
    get_document,
    init_db,
    list_documents,
    list_events,
    list_quotes,
    search_passages,
    upsert_claim,
    upsert_document,
    upsert_passage,
    upsert_quote,
)

__all__ = [
    "append_event",
    "connect",
    "count_documents",
    "create_run",
    "get_claim",
    "get_document",
    "init_db",
    "list_documents",
    "list_events",
    "list_quotes",
    "search_passages",
    "upsert_claim",
    "upsert_document",
    "upsert_passage",
    "upsert_quote",
]
