"""LangChain clients pointed at the commandcode gateway."""

from langchain_anthropic import ChatAnthropic
from langchain_core.language_models import BaseChatModel
from langchain_openai import ChatOpenAI
from pydantic import SecretStr

from pramaan.config import Settings
from pramaan.llm.registry import ModelSpec, Role, spec_for


class MissingAPIKeyError(RuntimeError):
    pass


def build_model(spec: ModelSpec, settings: Settings | None = None) -> BaseChatModel:
    resolved = settings or Settings()
    if resolved.api_key is None:
        raise MissingAPIKeyError("Set CMD_API_KEY to call the model gateway.")

    secret = resolved.api_key.get_secret_value()
    if not secret:
        raise MissingAPIKeyError("CMD_API_KEY is empty.")

    key = SecretStr(secret)
    model_name = spec.model
    endpoint = spec.endpoint
    if resolved.cheap_mode:
        model_name = resolved.cheap_model
        endpoint = "chat/completions"
    if endpoint == "messages":
        return ChatAnthropic(
            model_name=model_name,
            api_key=key,
            base_url=resolved.anthropic_base_url,
            timeout=resolved.timeout_s,
            max_tokens_to_sample=resolved.max_output_tokens,
            stop=None,
        )
    return ChatOpenAI(
        model=model_name,
        api_key=key,
        base_url=resolved.openai_base_url,
        timeout=resolved.timeout_s,
        max_completion_tokens=resolved.max_output_tokens,
        temperature=0,
        use_responses_api=endpoint == "responses",
    )


def build_chat_model(role: Role, settings: Settings | None = None) -> BaseChatModel:
    return build_model(spec_for(role), settings)


__all__ = ["MissingAPIKeyError", "build_chat_model", "build_model"]
