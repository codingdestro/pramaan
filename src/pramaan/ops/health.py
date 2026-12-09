"""Pre-demo provider and model health checks."""

from collections.abc import Callable
from datetime import UTC, datetime
from time import perf_counter

from langchain_core.language_models import BaseChatModel
from pydantic import Field

from pramaan.config import Settings
from pramaan.data.providers.base import ProviderHealth
from pramaan.data.providers.filings import FilingSnapshotProvider
from pramaan.data.providers.nse_mcp import NseMcpProvider
from pramaan.data.providers.registry import ProviderRegistry
from pramaan.data.providers.yfinance import YFinanceProvider
from pramaan.domain.models import Contract
from pramaan.llm.client import MissingAPIKeyError, build_chat_model
from pramaan.llm.registry import MODELS, Role

DEFAULT_SNAPSHOT = "data/snapshots/demo/filings.jsonl"
ModelFactory = Callable[[Role, Settings], BaseChatModel]


class ModelCheck(Contract):
    model: str = Field(min_length=1)
    roles: tuple[Role, ...]
    ok: bool
    latency_ms: int = Field(ge=0)
    detail: str = ""
    checked_at: datetime


class HealthReport(Contract):
    ok: bool
    providers: tuple[ProviderHealth, ...]
    models: tuple[ModelCheck, ...]
    checked_at: datetime


def default_registry(snapshot: str = DEFAULT_SNAPSHOT) -> ProviderRegistry:
    registry = ProviderRegistry()
    registry.register(NseMcpProvider())
    registry.register(FilingSnapshotProvider(snapshot))
    registry.register(YFinanceProvider())
    return registry


def check_providers(
    registry: ProviderRegistry | None = None,
) -> tuple[ProviderHealth, ...]:
    return (registry or default_registry()).health()


def check_models(
    settings: Settings | None = None,
    *,
    ping: bool = True,
    factory: ModelFactory = build_chat_model,
) -> tuple[ModelCheck, ...]:
    resolved = settings or Settings()
    unique: dict[str, list[Role]] = {}
    for role, spec in MODELS.items():
        name = resolved.cheap_model if resolved.cheap_mode else spec.model
        unique.setdefault(name, []).append(role)
    checks: list[ModelCheck] = []
    for model_name, roles in sorted(unique.items()):
        started = perf_counter()
        ok = True
        detail = "configured"
        if resolved.api_key is None:
            ok = False
            detail = "CMD_API_KEY is missing"
        elif ping:
            try:
                model = factory(roles[0], resolved)
                model.invoke("Reply with the single word OK.")
                detail = "pinged"
            except MissingAPIKeyError as exc:
                ok = False
                detail = str(exc)
            except Exception as exc:
                ok = False
                detail = str(exc)[:200]
        checks.append(
            ModelCheck(
                model=model_name,
                roles=tuple(roles),
                ok=ok,
                latency_ms=int((perf_counter() - started) * 1000),
                detail=detail,
                checked_at=datetime.now(UTC),
            )
        )
    return tuple(checks)


def check_all(
    *,
    ping: bool = True,
    registry: ProviderRegistry | None = None,
    settings: Settings | None = None,
    factory: ModelFactory = build_chat_model,
) -> HealthReport:
    providers = check_providers(registry)
    models = check_models(settings, ping=ping, factory=factory)
    return HealthReport(
        ok=all(provider.ok for provider in providers) and all(model.ok for model in models),
        providers=providers,
        models=models,
        checked_at=datetime.now(UTC),
    )
