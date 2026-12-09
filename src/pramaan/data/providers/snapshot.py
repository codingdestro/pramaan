"""Content-addressed provider payload snapshots."""

import sqlite3
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256


@dataclass(frozen=True)
class Snapshot:
    digest: str
    source: str
    url: str | None
    fetched_at: datetime
    body: str


class SnapshotCache:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def put(self, source: str, url: str | None, fetched_at: datetime, body: str) -> str:
        digest = sha256(body.encode("utf-8")).hexdigest()
        self._conn.execute(
            """
            INSERT INTO provider_payloads (hash, source, url, fetched_at, body)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(hash) DO NOTHING
            """,
            (digest, source, url, fetched_at.isoformat(), body),
        )
        self._conn.commit()
        return digest

    def get(self, digest: str) -> Snapshot | None:
        row = self._conn.execute(
            "SELECT hash, source, url, fetched_at, body FROM provider_payloads WHERE hash = ?",
            (digest,),
        ).fetchone()
        if row is None:
            return None
        return Snapshot(
            digest=row["hash"],
            source=row["source"],
            url=row["url"],
            fetched_at=datetime.fromisoformat(row["fetched_at"]),
            body=row["body"],
        )
