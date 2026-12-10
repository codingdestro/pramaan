"""Fetch a public filing URL into a Document without executing it."""

import ipaddress
import socket
from collections.abc import Callable
from datetime import UTC, datetime
from hashlib import sha256
from html.parser import HTMLParser
from io import BytesIO
from urllib.parse import urljoin, urlsplit

import httpx
from pypdf import PdfReader

from pramaan.domain.ids import document_id
from pramaan.domain.models import Document, Symbol, TrustTier

MAX_BYTES = 8_000_000
MAX_REDIRECTS = 4
TIMEOUT_S = 15.0
ALLOWED_MEDIA = {
    "text/html",
    "application/xhtml+xml",
    "text/plain",
    "application/pdf",
}
Resolver = Callable[[str], list[str]]


class UrlFetchError(RuntimeError):
    pass


def _default_resolver(host: str) -> list[str]:
    infos = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    return [str(info[4][0]) for info in infos]


def _validate_url(url: str, resolver: Resolver) -> str:
    parsed = urlsplit(url)
    if parsed.scheme.lower() not in ("http", "https"):
        raise UrlFetchError("Only http and https URLs are accepted.")
    if parsed.username or parsed.password:
        raise UrlFetchError("URLs with credentials are not accepted.")
    host = parsed.hostname
    if not host:
        raise UrlFetchError("The URL has no host.")
    if host.lower() in {"localhost", "localhost.localdomain"} or host.lower().endswith(".local"):
        raise UrlFetchError("The URL points to a local host.")
    try:
        port = parsed.port or (443 if parsed.scheme.lower() == "https" else 80)
    except ValueError as exc:
        raise UrlFetchError("The URL has an invalid port.") from exc
    if port not in (80, 443):
        raise UrlFetchError("Only ports 80 and 443 are accepted.")
    try:
        addresses = resolver(host)
    except OSError as exc:
        raise UrlFetchError("The URL host could not be resolved.") from exc
    if not addresses:
        raise UrlFetchError("The URL host did not resolve.")
    for address in addresses:
        try:
            ip = ipaddress.ip_address(address)
        except ValueError as exc:
            raise UrlFetchError("The URL host resolved to an invalid address.") from exc
        if not ip.is_global:
            raise UrlFetchError("The URL points to a private or reserved address.")
    return url


class _HtmlText(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title = ""
        self._in_title = False
        self._skip = 0
        self._parts: list[str] = []
        self._table_depth = 0
        self._rows: list[list[str]] = []
        self._row: list[str] = []
        self._cell: list[str] = []
        self._in_cell = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag in ("script", "style", "noscript"):
            self._skip += 1
            return
        if self._skip:
            return
        if tag == "title":
            self._in_title = True
            return
        if tag == "table":
            if self._table_depth == 0:
                self._rows = []
                self._row = []
                self._cell = []
                self._in_cell = False
            self._table_depth += 1
            return
        if self._table_depth:
            if tag == "tr":
                self._flush_row()
            elif tag in ("td", "th"):
                self._flush_cell()
                self._in_cell = True
            elif tag == "br":
                self._cell.append(" ")
            return
        if tag in ("p", "div", "section", "article", "li", "br", "h1", "h2", "h3"):
            self._parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in ("script", "style", "noscript"):
            self._skip = max(0, self._skip - 1)
            return
        if self._skip:
            return
        if tag == "title":
            self._in_title = False
            return
        if self._table_depth:
            if tag in ("td", "th"):
                self._flush_cell()
            elif tag == "tr":
                self._flush_row()
            elif tag == "table":
                self._flush_row()
                self._table_depth -= 1
                if self._table_depth == 0:
                    self._emit_table()
            return
        if tag in ("p", "div", "li", "h1", "h2", "h3"):
            self._parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip:
            return
        if self._in_title:
            self.title += data
            return
        if self._table_depth:
            if self._in_cell:
                self._cell.append(data)
            return
        self._parts.append(data)

    def _flush_cell(self) -> None:
        if self._in_cell:
            self._row.append(" ".join("".join(self._cell).split()))
            self._cell = []
            self._in_cell = False

    def _flush_row(self) -> None:
        self._flush_cell()
        if self._row:
            self._rows.append(self._row)
            self._row = []

    def _emit_table(self) -> None:
        for row in self._rows:
            if len(row) >= 2 and any(cell for cell in row):
                self._parts.append("\n| " + " | ".join(row) + " |\n")
        self._rows = []

    def text(self) -> str:
        lines = [" ".join(line.split()) for line in "".join(self._parts).splitlines()]
        return "\n".join(line for line in lines if line)


def _pdf_text(content: bytes) -> tuple[str, str]:
    try:
        reader = PdfReader(BytesIO(content))
        title = ""
        if reader.metadata is not None and reader.metadata.title:
            title = str(reader.metadata.title)
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
    except Exception as exc:
        raise UrlFetchError("The PDF could not be read.") from exc
    if not text.strip():
        raise UrlFetchError("The PDF has no text layer. OCR is not supported.")
    return text, title


def _document(
    *,
    url: str,
    title: str,
    text: str,
    symbol: Symbol,
    tier: TrustTier,
    as_of: datetime,
    fetched_at: datetime,
    mime: str,
) -> Document:
    digest = sha256(text.encode("utf-8")).hexdigest()
    return Document(
        id=document_id("url", url, digest),
        tier=tier,
        source="url",
        url=url,
        title=title or url,
        symbols=(symbol,),
        published_at=as_of,
        fetched_at=fetched_at,
        content_hash=digest,
        mime=mime,
        text=text,
    )


def fetch_url_document(
    url: str,
    *,
    symbol: Symbol,
    tier: TrustTier,
    as_of: datetime,
    client: httpx.Client | None = None,
    resolver: Resolver | None = None,
    now: datetime | None = None,
    max_bytes: int = MAX_BYTES,
) -> Document:
    resolve = resolver or _default_resolver
    current = url
    owns_client = client is None
    http = client or httpx.Client(
        timeout=TIMEOUT_S,
        follow_redirects=False,
        headers={"User-Agent": "pramaan/0.1 (research; paper only)"},
    )
    try:
        for _ in range(MAX_REDIRECTS + 1):
            _validate_url(current, resolve)
            try:
                response = http.get(current, follow_redirects=False)
            except httpx.HTTPError as exc:
                raise UrlFetchError(f"The source could not be fetched: {exc}") from exc
            if response.is_redirect:
                location = response.headers.get("location")
                if not location:
                    raise UrlFetchError("The source returned a redirect without a location.")
                current = urljoin(current, location)
                continue
            if response.status_code >= 400:
                raise UrlFetchError(f"The source returned HTTP {response.status_code}.")
            length = response.headers.get("content-length")
            if length and int(length) > max_bytes:
                raise UrlFetchError("The source is larger than the allowed size.")
            content = response.content
            if len(content) > max_bytes:
                raise UrlFetchError("The source is larger than the allowed size.")
            media = (
                response.headers.get("content-type", "").split(";")[0].strip().lower()
                or "text/plain"
            )
            if media not in ALLOWED_MEDIA:
                raise UrlFetchError(f"Unsupported source type: {media}.")
            if media == "application/pdf":
                text, title = _pdf_text(content)
                mime = "application/pdf"
            else:
                raw = content.decode(response.encoding or "utf-8", errors="replace")
                if media in ("text/html", "application/xhtml+xml"):
                    parser = _HtmlText()
                    parser.feed(raw)
                    parser.close()
                    text = parser.text()
                    title = parser.title.strip()
                    mime = "text/plain"
                else:
                    text = raw
                    title = ""
                    mime = "text/plain"
            if not text.strip():
                raise UrlFetchError("The source has no readable text.")
            return _document(
                url=current,
                title=title,
                text=text,
                symbol=symbol,
                tier=tier,
                as_of=as_of,
                fetched_at=now or datetime.now(UTC),
                mime=mime,
            )
        raise UrlFetchError("The source redirected too many times.")
    finally:
        if owns_client:
            http.close()


__all__ = ["UrlFetchError", "fetch_url_document"]
