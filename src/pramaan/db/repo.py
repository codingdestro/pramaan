"""Repositories over the SQLite schema."""

import json
import sqlite3
from collections.abc import Sequence
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from pramaan.domain.ids import quote_id
from pramaan.domain.models import (
    Claim,
    Document,
    Passage,
    Quote,
    RunContext,
    TraceEvent,
    Verification,
)

SCHEMA_PATH = Path(__file__).with_name("schema.sql")


def connect(path: str | Path = "data/pramaan.db") -> sqlite3.Connection:
    db_path = Path(path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    conn.commit()


def _iso(value: datetime) -> str:
    return value.isoformat()


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


def _dump(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _dump_claim_value(value: Decimal | str) -> str:
    if isinstance(value, Decimal):
        return _dump({"kind": "decimal", "value": str(value)})
    return _dump({"kind": "str", "value": value})


def _load_claim_value(raw: str) -> Decimal | str:
    payload = json.loads(raw)
    if payload["kind"] == "decimal":
        return Decimal(payload["value"])
    return str(payload["value"])


def _document_from_row(row: sqlite3.Row) -> Document:
    return Document(
        id=row["id"],
        tier=row["tier"],
        source=row["source"],
        url=row["url"],
        title=row["title"],
        symbols=tuple(json.loads(row["symbols"])),
        published_at=row["published_at"],
        fetched_at=row["fetched_at"],
        content_hash=row["content_hash"],
        mime=row["mime"],
        text=row["text"],
    )


def _passage_from_row(row: sqlite3.Row) -> Passage:
    return Passage(
        id=row["id"],
        doc_id=row["doc_id"],
        char_start=row["char_start"],
        char_end=row["char_end"],
        page=row["page"],
        text=row["text"],
    )


def upsert_document(conn: sqlite3.Connection, doc: Document) -> None:
    conn.execute(
        """
        INSERT INTO documents
          (id, tier, source, url, title, symbols, published_at, fetched_at,
           content_hash, mime, text)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT DO NOTHING
        """,
        (
            doc.id,
            doc.tier,
            doc.source,
            doc.url,
            doc.title,
            _dump(list(doc.symbols)),
            _iso(doc.published_at),
            _iso(doc.fetched_at),
            doc.content_hash,
            doc.mime,
            doc.text,
        ),
    )
    conn.commit()


def get_document(conn: sqlite3.Connection, doc_id: str) -> Document | None:
    row = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
    return None if row is None else _document_from_row(row)


def get_document_by_hash(conn: sqlite3.Connection, content_hash: str) -> Document | None:
    row = conn.execute("SELECT * FROM documents WHERE content_hash = ?", (content_hash,)).fetchone()
    return None if row is None else _document_from_row(row)


def list_documents(conn: sqlite3.Connection) -> list[Document]:
    rows = conn.execute("SELECT * FROM documents ORDER BY published_at, id").fetchall()
    return [_document_from_row(row) for row in rows]


def count_documents(conn: sqlite3.Connection) -> int:
    row = conn.execute("SELECT COUNT(*) AS n FROM documents").fetchone()
    return int(row["n"])


def upsert_quote(conn: sqlite3.Connection, quote: Quote) -> None:
    conn.execute(
        """
        INSERT INTO quotes (id, symbol, price, change_pct, as_of, source)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(id) DO NOTHING
        """,
        (
            quote_id(quote.symbol, quote.source, quote.as_of),
            quote.symbol,
            str(quote.price),
            quote.change_pct,
            quote.as_of.isoformat(),
            quote.source,
        ),
    )
    conn.commit()


def list_quotes(conn: sqlite3.Connection, symbol: str) -> list[Quote]:
    rows = conn.execute(
        "SELECT * FROM quotes WHERE symbol = ? ORDER BY as_of", (symbol,)
    ).fetchall()
    return [
        Quote(
            symbol=row["symbol"],
            price=Decimal(row["price"]),
            change_pct=row["change_pct"],
            as_of=row["as_of"],
            source=row["source"],
        )
        for row in rows
    ]


def upsert_passage(conn: sqlite3.Connection, passage: Passage) -> None:
    cursor = conn.execute(
        """
        INSERT INTO passages (id, doc_id, char_start, char_end, page, text)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(id) DO NOTHING
        """,
        (
            passage.id,
            passage.doc_id,
            passage.char_start,
            passage.char_end,
            passage.page,
            passage.text,
        ),
    )
    if cursor.rowcount == 1:
        conn.execute(
            "INSERT INTO passages_fts (passage_id, doc_id, text) VALUES (?, ?, ?)",
            (passage.id, passage.doc_id, passage.text),
        )
    conn.commit()


def route_documents(
    conn: sqlite3.Connection, symbol: str, as_of: datetime, limit: int = 12
) -> list[Document]:
    rows = conn.execute(
        """
        SELECT * FROM documents
        WHERE symbols LIKE ?
          AND julianday(published_at) <= julianday(?)
        ORDER BY published_at DESC, id
        LIMIT ?
        """,
        (f'%"{symbol}"%', as_of.isoformat(), limit),
    ).fetchall()
    return [_document_from_row(row) for row in rows]


def search_passages(conn: sqlite3.Connection, query: str, limit: int = 10) -> list[Passage]:
    rows = conn.execute(
        """
        SELECT p.id, p.doc_id, p.char_start, p.char_end, p.page, p.text
        FROM passages_fts
        JOIN passages p ON p.id = passages_fts.passage_id
        WHERE passages_fts MATCH ?
        ORDER BY rank
        LIMIT ?
        """,
        (query, limit),
    ).fetchall()
    return [_passage_from_row(row) for row in rows]


def search_passages_in(
    conn: sqlite3.Connection, query: str, doc_ids: Sequence[str], limit: int = 40
) -> list[Passage]:
    ids = list(dict.fromkeys(doc_ids))
    if not ids:
        return []
    placeholders = ",".join("?" for _ in ids)
    rows = conn.execute(
        f"""
        SELECT p.id, p.doc_id, p.char_start, p.char_end, p.page, p.text
        FROM passages_fts
        JOIN passages p ON p.id = passages_fts.passage_id
        WHERE passages_fts MATCH ? AND p.doc_id IN ({placeholders})
        ORDER BY rank
        LIMIT ?
        """,
        (query, *ids, limit),
    ).fetchall()
    return [_passage_from_row(row) for row in rows]


def upsert_claim(conn: sqlite3.Connection, claim: Claim, run_id: str) -> None:
    conn.execute(
        """
        INSERT INTO claims
          (id, run_id, subject, predicate, value, unit, as_of, tier, status,
           verification, passages)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(id) DO NOTHING
        """,
        (
            claim.id,
            run_id,
            claim.subject,
            claim.predicate,
            _dump_claim_value(claim.value),
            claim.unit,
            claim.as_of.isoformat(),
            claim.tier,
            claim.status,
            claim.verification.model_dump_json(),
            _dump([passage.model_dump(mode="json") for passage in claim.passages]),
        ),
    )
    conn.commit()


def _claim_from_row(row: sqlite3.Row) -> Claim:
    return Claim(
        id=row["id"],
        subject=row["subject"],
        predicate=row["predicate"],
        value=_load_claim_value(row["value"]),
        unit=row["unit"],
        as_of=row["as_of"],
        tier=row["tier"],
        passages=tuple(Passage.model_validate(item) for item in json.loads(row["passages"])),
        status=row["status"],
        verification=Verification.model_validate_json(row["verification"]),
    )


def get_claim(conn: sqlite3.Connection, claim_id: str) -> Claim | None:
    row = conn.execute("SELECT * FROM claims WHERE id = ?", (claim_id,)).fetchone()
    return None if row is None else _claim_from_row(row)


def list_claims(conn: sqlite3.Connection, run_id: str) -> list[Claim]:
    rows = conn.execute("SELECT * FROM claims WHERE run_id = ? ORDER BY id", (run_id,)).fetchall()
    return [_claim_from_row(row) for row in rows]


def update_claim_verification(conn: sqlite3.Connection, claim: Claim) -> None:
    cursor = conn.execute(
        "UPDATE claims SET status = ?, verification = ? WHERE id = ?",
        (claim.status, claim.verification.model_dump_json(), claim.id),
    )
    if cursor.rowcount != 1:
        raise KeyError(claim.id)
    conn.commit()


def create_run(conn: sqlite3.Connection, run: RunContext) -> None:
    conn.execute(
        """
        INSERT INTO runs
          (id, symbol, as_of, mode, parent_run_id, status, cost_usd, latency_ms,
           created_at)
        VALUES (?, ?, ?, ?, ?, 'queued', 0, 0, ?)
        ON CONFLICT(id) DO NOTHING
        """,
        (
            run.id,
            run.symbol,
            _iso(run.as_of),
            run.mode,
            run.parent_run_id,
            _now_iso(),
        ),
    )
    conn.commit()


def append_event(conn: sqlite3.Connection, run_id: str, event: TraceEvent) -> None:
    conn.execute(
        """
        INSERT INTO run_events
          (run_id, seq, stage, payload, at, duration_ms, cost_usd)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            run_id,
            event.seq,
            event.stage,
            _dump(event.payload),
            _iso(event.at),
            event.duration_ms,
            event.cost_usd,
        ),
    )
    conn.commit()


def list_events(conn: sqlite3.Connection, run_id: str) -> list[TraceEvent]:
    rows = conn.execute(
        "SELECT * FROM run_events WHERE run_id = ? ORDER BY seq", (run_id,)
    ).fetchall()
    return [
        TraceEvent(
            seq=row["seq"],
            stage=row["stage"],
            payload=json.loads(row["payload"]),
            at=row["at"],
            duration_ms=row["duration_ms"],
            cost_usd=row["cost_usd"],
        )
        for row in rows
    ]


__all__ = [
    "append_event",
    "connect",
    "count_documents",
    "create_run",
    "get_claim",
    "get_document",
    "init_db",
    "list_claims",
    "list_documents",
    "list_events",
    "list_quotes",
    "route_documents",
    "search_passages",
    "search_passages_in",
    "upsert_claim",
    "upsert_document",
    "upsert_passage",
    "upsert_quote",
    "update_claim_verification",
]
