"""Provider registry and health checks."""

from datetime import UTC, datetime
from time import perf_counter

from pramaan.data.providers.base import Provider, ProviderHealth


class ProviderRegistry:
    def __init__(self) -> None:
        self._providers: dict[str, Provider] = {}

    def register(self, provider: Provider) -> None:
        if provider.name in self._providers:
            raise ValueError(f"provider already registered: {provider.name}")
        self._providers[provider.name] = provider

    def get(self, name: str) -> Provider:
        return self._providers[name]

    def all(self) -> tuple[Provider, ...]:
        return tuple(self._providers.values())

    def health(self) -> tuple[ProviderHealth, ...]:
        results: list[ProviderHealth] = []
        for provider in self._providers.values():
            started = perf_counter()
            try:
                results.append(provider.health())
            except Exception as exc:
                elapsed = int((perf_counter() - started) * 1000)
                results.append(
                    ProviderHealth(
                        name=provider.name,
                        ok=False,
                        latency_ms=elapsed,
                        detail=str(exc),
                        checked_at=datetime.now(UTC),
                    )
                )
        return tuple(results)
