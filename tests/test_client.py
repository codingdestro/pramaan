import pytest
from langchain_anthropic import ChatAnthropic
from langchain_openai import ChatOpenAI
from pydantic import SecretStr

from pramaan.config import Settings
from pramaan.llm.client import MissingAPIKeyError, build_chat_model, build_model
from pramaan.llm.registry import ModelSpec


def settings(**overrides):
    return Settings(_env_file=None, **overrides)


def test_missing_key_raises():
    with pytest.raises(MissingAPIKeyError):
        build_chat_model("judge", settings(api_key=None))


def test_empty_key_raises():
    with pytest.raises(MissingAPIKeyError):
        build_chat_model("judge", settings(api_key=SecretStr("")))


def test_judge_uses_the_openai_adapter():
    model = build_chat_model("judge", settings(api_key=SecretStr("dummy")))
    assert isinstance(model, ChatOpenAI)
    assert model.openai_api_base == "https://api.commandcode.ai/provider/v1"


def test_forecaster_uses_the_anthropic_adapter():
    model = build_chat_model("forecaster", settings(api_key=SecretStr("dummy")))
    assert isinstance(model, ChatAnthropic)
    assert model.anthropic_api_url == "https://api.commandcode.ai/provider"
    assert model.temperature is None


def test_responses_endpoint_builds():
    spec = ModelSpec(
        model="gpt-6.2-astra",
        endpoint="responses",
        max_context=1_050_000,
        note="test",
    )
    model = build_model(spec, settings(api_key=SecretStr("dummy")))
    assert isinstance(model, ChatOpenAI)
    assert model.use_responses_api is True


def test_cheap_mode_forces_the_cheap_model():
    model = build_chat_model(
        "forecaster",
        settings(api_key=SecretStr("dummy"), cheap_mode=True),
    )

    assert isinstance(model, ChatOpenAI)
    assert model.model_name == "deepseek/deepseek-v4-flash"


def test_cmd_api_key_env_alias(monkeypatch):
    monkeypatch.setenv("CMD_API_KEY", "from-env")
    resolved = Settings(_env_file=None)
    assert resolved.api_key is not None
    assert resolved.api_key.get_secret_value() == "from-env"
