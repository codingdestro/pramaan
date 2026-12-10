"""Regulated news RSS provider."""

import re
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from hashlib import sha256
from html import unescape
from time import perf_counter
from xml.etree import ElementTree

import httpx

from pramaan.data.providers.base import ProviderHealth, ProviderResult
from pramaan.domain.ids import document_id
from pramaan.domain.models import Document, Symbol


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _clean(value: str) -> str:
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", value)).split())


def _normalise(value: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9]+", " ", value.lower()).split())


def _matches_symbol(text: str, symbol: Symbol) -> bool:
    base = _normalise(symbol.split(".")[0])
    return not base or base in _normalise(text)


def _parse_feed(xml: str, symbol: Symbol, fetched_at: datetime) -> list[Document]:
    root = ElementTree.fromstring(xml)
    documents: list[Document] = []
    for item in root.iter("item"):
        title = _clean(item.findtext("title") or "")
        link = (item.findtext("link") or "").strip()
        published_raw = item.findtext("pubDate")
        if not title or not link or not published_raw:
            continue
        try:
            published = parsedate_to_datetime(published_raw)
        except (TypeError, ValueError):
            continue
        if published.tzinfo is None:
            published = published.replace(tzinfo=UTC)
        excerpt = _clean(item.findtext("description") or "")[:400]
        text = f"{title}\n\n{excerpt}".strip()
        digest = sha256(text.encode("utf-8")).hexdigest()
        documents.append(
            Document(
                id=document_id("news", link, digest),
                tier="regulated_news",
                source="news",
                url=link,
                title=title,
                symbols=(symbol,),
                published_at=published,
                fetched_at=fetched_at,
                content_hash=digest,
                mime="text/plain",
                text=text,
            )
        )
    return documents


class NewsRssProvider:
    name = "news"

    def __init__(
        self,
        feeds: Sequence[str],
        *,
        fetcher: Callable[[str], str] | None = None,
        clock: Callable[[], datetime] = _utc_now,
        timeout_s: float = 10.0,
    ) -> None:
        self._feeds = tuple(feeds)
        self._fetcher = fetcher
        self._clock = clock
        self._timeout_s = timeout_s

    def _fetch_text(self, url: str) -> str:
        if self._fetcher is not None:
            return self._fetcher(url)
        response = httpx.get(url, timeout=self._timeout_s, headers={"User-Agent": "pramaan/0.1"})
        response.raise_for_status()
        return response.text

    def _documents(self, symbol: Symbol, fetched_at: datetime) -> tuple[list[Document], list[str]]:
        documents: list[Document] = []
        errors: list[str] = []
        for feed in self._feeds:
            try:
                xml = self._fetch_text(feed)
            except Exception as exc:
                errors.append(f"{feed}: {exc}")
                continue
            try:
                parsed = _parse_feed(xml, symbol, fetched_at)
                documents.extend(
                    document
                    for document in parsed
                    if _matches_symbol(f"{document.title} {document.text}", symbol)
                )
            except Exception as exc:
                errors.append(f"{feed}: {exc}")
        return documents, errors

    def fetch(self, symbol: Symbol, as_of: datetime) -> ProviderResult:
        documents, errors = self._documents(symbol, self._clock())
        seen: dict[str, Document] = {}
        for document in documents:
            if document.published_at <= as_of:
                seen.setdefault(document.content_hash, document)
        return ProviderResult(
            documents=tuple(seen.values()),
            error="; ".join(errors) if errors else None,
        )

    def health(self) -> ProviderHealth:
        if not self._feeds:
            return ProviderHealth(
                name=self.name,
                ok=False,
                latency_ms=0,
                detail="no feeds",
                checked_at=self._clock(),
            )
        started = perf_counter()
        try:
            documents = _parse_feed(self._fetch_text(self._feeds[0]), "DEMO.NS", self._clock())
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
            detail=f"{len(documents)} items",
            checked_at=self._clock(),
        )
