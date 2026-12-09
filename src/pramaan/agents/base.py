"""Chat model seam shared by the agents."""

from typing import Protocol

from langchain_core.messages import BaseMessage


class ChatInvoker(Protocol):
    def invoke(self, input: str) -> BaseMessage: ...
