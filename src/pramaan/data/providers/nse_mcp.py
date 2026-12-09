"""NSE cash-market MCP provider."""

import json
from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal
from time import perf_counter
from typing import Any

import httpx

from pramaan.data.providers.base import ProviderHealth, ProviderResult
from pramaan.domain.models import Quote, Symbol

DEFAULT_URL = "https://mcp.nseindia.in/cmmkt/mcp"
ACCEPT = "application/json, text/event-stream"
IST = timezone(timedelta(hours=5, minutes=30))


class NseError(RuntimeError):
    pass


def _parse_timestamp(value: str) -> datetime:
    text = value.strip()
    if text.endswith("Z"):
        text = f"{text[:-1]}+00:00"
    head, dot, tail = text.partition(".")
    if dot:
        for sign in ("+", "-"):
            if sign in tail:
                fraction, _, zone = tail.partition(sign)
                text = f"{head}.{fraction[:6]}{sign}{zone}"
                break
        else:
            text = f"{head}.{tail[:6]}"
    return datetime.fromisoformat(text)


def _extract_text(result: dict[str, Any]) -> str:
    content = result.get("content") or []
    if not content:
        return ""
    return str(content[0].get("text", ""))


class NseMcpProvider:
    name = "nse_mcp"

    def __init__(
        self,
        *,
        url: str = DEFAULT_URL,
        timeout_s: float = 10.0,
        client: httpx.Client | None = None,
    ) -> None:
        self._url = url
        self._timeout_s = timeout_s
        self._client = client

    def _post_once(self, payload: dict[str, Any], headers: dict[str, str]) -> httpx.Response:
        if self._client is not None:
            return self._client.post(self._url, json=payload, headers=headers)
        return httpx.post(self._url, json=payload, headers=headers, timeout=self._timeout_s)

    def _post(self, payload: dict[str, Any]) -> dict[str, Any]:
        headers = {"Accept": ACCEPT}
        response: httpx.Response | None = None
        last_error: Exception | None = None
        for attempt in range(2):
            try:
                candidate = self._post_once(payload, headers)
                candidate.raise_for_status()
                response = candidate
                break
            except httpx.HTTPStatusError as exc:
                last_error = exc
                if exc.response.status_code < 500 or attempt == 1:
                    raise
            except httpx.TransportError as exc:
                last_error = exc
                if attempt == 1:
                    raise
        if response is None:
            raise last_error or NseError("request failed")
        data = response.json()
        if not isinstance(data, dict):
            raise NseError("unexpected response shape")
        if "error" in data:
            raise NseError(str(data["error"]))
        return data

    def _rpc(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        data = self._post({"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
        result = data.get("result")
        if not isinstance(result, dict):
            raise NseError("missing result")
        return result

    def _as_of(self, payload: dict[str, Any]) -> datetime:
        updated = payload.get("updatedAt")
        if updated:
            return _parse_timestamp(str(updated))
        stock = payload.get("stock") or {}
        latest = stock.get("latestTimestamp")
        if latest:
            return datetime.fromisoformat(str(latest)).replace(tzinfo=IST)
        raise NseError("missing quote timestamp")

    def health(self) -> ProviderHealth:
        started = perf_counter()
        try:
            self._rpc("tools/list", {})
        except Exception as exc:
            elapsed = int((perf_counter() - started) * 1000)
            return ProviderHealth(
                name=self.name,
                ok=False,
                latency_ms=elapsed,
                detail=str(exc),
                checked_at=datetime.now(UTC),
            )
        elapsed = int((perf_counter() - started) * 1000)
        return ProviderHealth(
            name=self.name,
            ok=True,
            latency_ms=elapsed,
            detail="tools/list",
            checked_at=datetime.now(UTC),
        )

    def fetch(self, symbol: Symbol, as_of: datetime) -> ProviderResult:
        ticker = symbol.removesuffix(".NS").removesuffix(".BO")
        try:
            result = self._rpc(
                "tools/call",
                {
                    "name": "cm_get_stock_quote",
                    "arguments": {"symbol": ticker},
                },
            )
            payload = json.loads(_extract_text(result) or "{}")
            if "error" in payload:
                return ProviderResult(error=str(payload["error"]))
            stock = payload.get("stock") or {}
            price = stock.get("lastTradedPrice")
            if price is None:
                return ProviderResult(error="missing lastTradedPrice")
            quote = Quote(
                symbol=symbol,
                price=Decimal(str(price)),
                change_pct=stock.get("perChange"),
                as_of=self._as_of(payload),
                source=self.name,
            )
            return ProviderResult(quotes=(quote,))
        except Exception as exc:
            return ProviderResult(error=str(exc))
