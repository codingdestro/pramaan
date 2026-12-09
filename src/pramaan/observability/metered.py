"""Chat model wrapper that records token usage and cost."""

from datetime import UTC, datetime

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import BaseMessage

from pramaan.observability.usage import UsageLedger


class MeteredChatModel:
    def __init__(
        self,
        model: BaseChatModel,
        *,
        stage: str,
        model_name: str,
        ledger: UsageLedger,
    ) -> None:
        self._model = model
        self._stage = stage
        self._model_name = model_name
        self._ledger = ledger

    def invoke(self, input: str) -> BaseMessage:
        started = datetime.now(UTC)
        response = self._model.invoke(input)
        usage = getattr(response, "usage_metadata", None)
        if isinstance(usage, dict):
            details = usage.get("input_token_details")
            cache_read = int(details.get("cache_read", 0)) if isinstance(details, dict) else 0
            self._ledger.record(
                stage=self._stage,
                model=self._model_name,
                input_tokens=int(usage.get("input_tokens", 0)),
                output_tokens=int(usage.get("output_tokens", 0)),
                cache_read_tokens=cache_read,
                at=started,
            )
        return response
