from datetime import UTC, datetime

import httpx
import pytest

from pramaan.data.url import UrlFetchError, fetch_url_document
from pramaan.extraction import extract_claims

NOW = datetime(2026, 12, 10, 9, 0, tzinfo=UTC)
PUBLIC = lambda host: ["93.184.216.34"]  # noqa: E731


def a_client(handler) -> httpx.Client:
    return httpx.Client(
        transport=httpx.MockTransport(handler),
        follow_redirects=False,
    )


def test_html_table_becomes_pipe_rows_and_claims():
    html = """
    <html><head><title>Reliance Q2 results</title></head>
    <body><p>Results table.</p>
    <table>
      <tr><th>Metric</th><th>Value</th><th>Unit</th></tr>
      <tr><td>Revenue</td><td>1250</td><td>crore</td></tr>
      <tr><td>Net profit</td><td>140</td><td>crore</td></tr>
    </table></body></html>
    """

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "text/html; charset=utf-8"},
            text=html,
        )

    document = fetch_url_document(
        "https://filings.example.com/q2",
        symbol="RELIANCE.NS",
        tier="exchange_filing",
        as_of=NOW,
        client=a_client(handler),
        resolver=PUBLIC,
        now=NOW,
    )

    assert document.title == "Reliance Q2 results"
    assert document.source == "url"
    assert document.url == "https://filings.example.com/q2"
    assert document.symbols == ("RELIANCE.NS",)
    assert document.tier == "exchange_filing"
    assert "| Revenue | 1250 | crore |" in document.text
    claims = extract_claims(document, "run_0123456789abcdef")
    assert {claim.predicate for claim in claims} == {"revenue", "net_profit"}


def test_plain_text_is_kept():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "text/plain"},
            text="Revenue 1250 crore",
        )

    document = fetch_url_document(
        "https://filings.example.com/notes",
        symbol="RELIANCE.NS",
        tier="company_release",
        as_of=NOW,
        client=a_client(handler),
        resolver=PUBLIC,
    )

    assert document.text == "Revenue 1250 crore"


def test_private_hosts_are_rejected_before_fetch():
    with pytest.raises(UrlFetchError, match="private"):
        fetch_url_document(
            "http://127.0.0.1/admin",
            symbol="RELIANCE.NS",
            tier="user_supplied",
            as_of=NOW,
            resolver=lambda host: ["127.0.0.1"],
        )


def test_non_http_schemes_are_rejected():
    with pytest.raises(UrlFetchError, match="http and https"):
        fetch_url_document(
            "file:///etc/passwd",
            symbol="RELIANCE.NS",
            tier="user_supplied",
            as_of=NOW,
            resolver=PUBLIC,
        )


def test_redirect_to_private_is_rejected():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            302,
            headers={"location": "http://127.0.0.1/private"},
        )

    def resolver(host: str) -> list[str]:
        return ["127.0.0.1"] if host == "127.0.0.1" else ["93.184.216.34"]

    with pytest.raises(UrlFetchError, match="private"):
        fetch_url_document(
            "https://filings.example.com/redirect",
            symbol="RELIANCE.NS",
            tier="user_supplied",
            as_of=NOW,
            client=a_client(handler),
            resolver=resolver,
        )


def test_unsupported_types_are_rejected():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "application/zip"},
            content=b"PK",
        )

    with pytest.raises(UrlFetchError, match="Unsupported"):
        fetch_url_document(
            "https://filings.example.com/archive",
            symbol="RELIANCE.NS",
            tier="user_supplied",
            as_of=NOW,
            client=a_client(handler),
            resolver=PUBLIC,
        )


def test_size_limit_is_enforced():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "text/plain"},
            text="Revenue 1250 crore",
        )

    with pytest.raises(UrlFetchError, match="larger"):
        fetch_url_document(
            "https://filings.example.com/large",
            symbol="RELIANCE.NS",
            tier="user_supplied",
            as_of=NOW,
            client=a_client(handler),
            resolver=PUBLIC,
            max_bytes=5,
        )


def test_broken_pdf_fails_humanly():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "application/pdf"},
            content=b"not a pdf",
        )

    with pytest.raises(UrlFetchError, match="PDF"):
        fetch_url_document(
            "https://filings.example.com/result.pdf",
            symbol="RELIANCE.NS",
            tier="exchange_filing",
            as_of=NOW,
            client=a_client(handler),
            resolver=PUBLIC,
        )
