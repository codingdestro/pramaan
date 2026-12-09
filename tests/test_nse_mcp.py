import json
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import httpx
import pytest

from pramaan.data.providers.nse_mcp import NseMcpProvider

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)
FIXTURE = Path(__file__).parent / "fixtures" / "nse" / "quote_reliance.json"


def client_with(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_fetch_returns_a_quote_and_strips_the_suffix():
    seen = {}

    def handler(request):
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json=json.loads(FIXTURE.read_text()))

    provider = NseMcpProvider(client=client_with(handler))
    result = provider.fetch("RELIANCE.NS", NOW)

    assert result.error is None
    quote = result.quotes[0]
    assert quote.symbol == "RELIANCE.NS"
    assert quote.price == Decimal("1324.9")
    assert quote.change_pct == pytest.approx(-0.17)
    assert quote.source == "nse_mcp"
    assert seen["body"]["params"]["arguments"]["symbol"] == "RELIANCE"


def test_fetch_sends_the_streamable_accept_header():
    seen = {}

    def handler(request):
        seen["accept"] = request.headers.get("accept")
        return httpx.Response(200, json=json.loads(FIXTURE.read_text()))

    NseMcpProvider(client=client_with(handler)).fetch("RELIANCE.NS", NOW)

    assert "text/event-stream" in seen["accept"]


def test_fetch_retries_a_transport_error():
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        if calls["n"] == 1:
            raise httpx.ConnectError("down")
        return httpx.Response(200, json=json.loads(FIXTURE.read_text()))

    result = NseMcpProvider(client=client_with(handler)).fetch("RELIANCE.NS", NOW)

    assert result.error is None
    assert len(result.quotes) == 1
    assert calls["n"] == 2


def test_fetch_reports_a_tool_error():
    def handler(request):
        return httpx.Response(
            200,
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "result": {
                    "content": [{"type": "text", "text": '{"error":"Symbol X not found"}'}],
                    "isError": False,
                },
            },
        )

    result = NseMcpProvider(client=client_with(handler)).fetch("X.NS", NOW)

    assert result.quotes == ()
    assert result.error is not None
    assert "not found" in result.error


def test_fetch_reports_a_transport_error():
    def handler(request):
        raise httpx.ConnectError("down")

    result = NseMcpProvider(client=client_with(handler)).fetch("RELIANCE.NS", NOW)

    assert result.quotes == ()
    assert result.error is not None
    assert "down" in result.error


def test_health_reports_ok():
    def handler(request):
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "result": {"tools": []}})

    health = NseMcpProvider(client=client_with(handler)).health()

    assert health.ok is True
    assert health.name == "nse_mcp"
    assert health.latency_ms >= 0


def test_health_reports_http_failure():
    def handler(request):
        return httpx.Response(500, text="boom")

    health = NseMcpProvider(client=client_with(handler)).health()

    assert health.ok is False
    assert "500" in health.detail
