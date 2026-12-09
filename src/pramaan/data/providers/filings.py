"""Curated filing snapshots."""

import json
from collections.abc import Callable
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from time import perf_counter

from pramaan.data.providers.base import ProviderHealth, ProviderResult
from pramaan.domain.ids import document_id
from pramaan.domain.models import Document, Symbol


def _utc_now() -> datetime:
    return datetime.now(UTC)


class FilingSnapshotProvider:
    name = "filings"

    def __init__(self, path: str | Path, *, clock: Callable[[], datetime] = _utc_now) -> None:
        self._path = Path(path)
        self._clock = clock

    def _load(self) -> list[Document]:
        records = [
            json.loads(line)
            for line in self._path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        documents: list[Document] = []
        for record in records:
            text = str(record["text"])
            digest = sha256(text.encode("utf-8")).hexdigest()
            source = str(record.get("source", "snapshot"))
            url = record.get("url")
            symbols = record.get("symbols") or [record["symbol"]]
            documents.append(
                Document(
                    id=document_id(source, url, digest),
                    tier=record.get("tier", "exchange_filing"),
                    source=source,
                    url=url,
                    title=str(record["title"]),
                    symbols=tuple(symbols),
                    published_at=record["published_at"],
                    fetched_at=record.get("fetched_at") or self._clock(),
                    content_hash=digest,
                    mime="text/plain",
                    text=text,
                )
            )
        return documents

    def health(self) -> ProviderHealth:
        started = perf_counter()
        try:
            documents = self._load()
        except Exception as exc:
            return ProviderHealth(
                name=self.name,
                ok=False,
                latency_ms=int((perf_counter() - started) * 1000),
                detail=str(exc),
                checked_at=self._clock(),
            )
        return ProviderHealth(
            name=self.name,
            ok=True,
            latency_ms=int((perf_counter() - started) * 1000),
            detail=f"{len(documents)} records",
            checked_at=self._clock(),
        )

    def fetch(self, symbol: Symbol, as_of: datetime) -> ProviderResult:
        try:
            documents = [
                document
                for document in self._load()
                if symbol in document.symbols and document.published_at <= as_of
            ]
        except Exception as exc:
            return ProviderResult(error=str(exc))
        return ProviderResult(documents=tuple(documents))
