from datetime import UTC, datetime
from decimal import Decimal

import pytest

from pramaan.data.providers.base import ProviderHealth, ProviderResult
from pramaan.data.providers.registry import ProviderRegistry
from pramaan.data.providers.snapshot import SnapshotCache
from pramaan.db.repo import connect, init_db
from pramaan.domain.models import Quote

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)


class FakeProvider:
    def __init__(self, name="fake", result=None, error=None):
        self.name = name
        self._result = result or ProviderResult()
        self._error = error

    def health(self):
        if self._error:
            raise RuntimeError(self._error)
        return ProviderHealth(name=self.name, ok=True, latency_ms=1, checked_at=NOW)

    def fetch(self, symbol, as_of):
        return self._result


def test_provider_result_defaults_to_empty():
    result = ProviderResult()
    assert result.documents == ()
    assert result.quotes == ()
    assert result.bars == ()
    assert result.stale is False
    assert result.error is None


def test_quote_roundtrips_through_a_provider_result():
    quote = Quote(
        symbol="RELIANCE.NS",
        price=Decimal("2900.50"),
        change_pct=1.2,
        as_of=NOW,
        source="nse",
    )
    result = ProviderResult(quotes=(quote,))
    assert result.quotes == (quote,)


def test_registry_registers_and_gets_providers():
    registry = ProviderRegistry()
    provider = FakeProvider()
    registry.register(provider)

    assert registry.get("fake") is provider
    assert registry.all() == (provider,)


def test_registry_rejects_duplicate_names():
    registry = ProviderRegistry()
    registry.register(FakeProvider())

    with pytest.raises(ValueError):
        registry.register(FakeProvider())


def test_health_keeps_a_healthy_result():
    registry = ProviderRegistry()
    registry.register(FakeProvider())

    assert registry.health() == (
        ProviderHealth(name="fake", ok=True, latency_ms=1, checked_at=NOW),
    )


def test_health_marks_a_failed_provider():
    registry = ProviderRegistry()
    registry.register(FakeProvider(error="down"))

    health = registry.health()[0]
    assert health.ok is False
    assert health.name == "fake"
    assert "down" in health.detail
    assert health.latency_ms >= 0


def test_snapshot_cache_roundtrip(tmp_path):
    conn = connect(tmp_path / "pramaan.db")
    init_db(conn)
    cache = SnapshotCache(conn)

    digest = cache.put("nse", "https://example.test/quote", NOW, '{"price": 1}')
    snapshot = cache.get(digest)

    assert snapshot is not None
    assert snapshot.body == '{"price": 1}'
    assert snapshot.source == "nse"
    assert snapshot.url == "https://example.test/quote"
    assert snapshot.fetched_at == NOW


def test_snapshot_cache_is_content_addressed(tmp_path):
    conn = connect(tmp_path / "pramaan.db")
    init_db(conn)
    cache = SnapshotCache(conn)

    first = cache.put("nse", None, NOW, "same")
    second = cache.put("nse", None, NOW, "same")
    other = cache.put("nse", None, NOW, "other")

    assert first == second
    assert first != other
    assert cache.get("missing") is None
