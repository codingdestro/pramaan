from datetime import UTC, datetime

from langchain_core.messages import AIMessage
from pydantic import SecretStr

from pramaan.config import Settings
from pramaan.data.providers.base import ProviderHealth
from pramaan.data.providers.registry import ProviderRegistry
from pramaan.llm.registry import MODELS, Role
from pramaan.ops.health import check_all, check_models, check_providers

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)


class FakeModel:
    def invoke(self, input: str) -> AIMessage:
        return AIMessage(content="OK")


class FakeProvider:
    name = "fake"

    def health(self) -> ProviderHealth:
        return ProviderHealth(
            name=self.name,
            ok=True,
            latency_ms=1,
            detail="ready",
            checked_at=NOW,
        )


def settings(*, cheap: bool = True, key: str | None = "test") -> Settings:
    return Settings(
        api_key=SecretStr(key) if key is not None else None,
        cheap_mode=cheap,
    )


def test_cheap_mode_pings_one_unique_model():
    calls: list[Role] = []

    def factory(role: Role, resolved: Settings) -> FakeModel:
        calls.append(role)
        return FakeModel()

    checks = check_models(settings(), factory=factory)  # type: ignore[arg-type]

    assert len(checks) == 1
    assert checks[0].model == "deepseek/deepseek-v4-flash"
    assert checks[0].ok is True
    assert len(checks[0].roles) == len(MODELS)
    assert calls == ["firewall"]


def test_production_mode_pings_each_unique_model():
    checks = check_models(
        settings(cheap=False),
        factory=lambda role, resolved: FakeModel(),
    )

    assert len(checks) == len({spec.model for spec in MODELS.values()})


def test_missing_key_fails_without_calling_a_model():
    def factory(role: Role, resolved: Settings) -> FakeModel:
        raise AssertionError("factory must not run without a key")

    checks = check_models(settings(key=None), factory=factory)  # type: ignore[arg-type]

    assert all(not check.ok for check in checks)
    assert all("CMD_API_KEY" in check.detail for check in checks)


def test_model_failure_is_reported():
    def factory(role: Role, resolved: Settings) -> FakeModel:
        raise RuntimeError("403 MODEL_NOT_IN_PLAN")

    checks = check_models(settings(), factory=factory)  # type: ignore[arg-type]

    assert checks[0].ok is False
    assert "403" in checks[0].detail


def test_provider_health_is_reported():
    registry = ProviderRegistry()
    registry.register(FakeProvider())  # type: ignore[arg-type]

    providers = check_providers(registry)

    assert providers[0].name == "fake"
    assert providers[0].ok is True


def test_check_all_combines_providers_and_models():
    registry = ProviderRegistry()
    registry.register(FakeProvider())  # type: ignore[arg-type]

    report = check_all(
        registry=registry,
        settings=settings(),
        factory=lambda role, resolved: FakeModel(),
    )

    assert report.ok is True
    assert len(report.providers) == 1
    assert len(report.models) == 1
