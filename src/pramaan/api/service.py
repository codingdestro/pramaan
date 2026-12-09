"""Service seam behind the HTTP routes."""

from typing import Protocol

from pramaan.api.schemas import (
    ClaimView,
    DiffView,
    FeedRequest,
    HealthView,
    RunRequest,
    RunStatus,
    VerdictView,
)


class RunService(Protocol):
    def start(self, request: RunRequest) -> RunStatus: ...

    def get(self, run_id: str) -> RunStatus | None: ...

    def runs(self) -> tuple[RunStatus, ...]: ...

    def feed(self, run_id: str, request: FeedRequest) -> RunStatus | None: ...

    def diff(self, run_id: str) -> DiffView | None: ...

    def latest_verdict(self, symbol: str) -> VerdictView | None: ...

    def claim(self, claim_id: str) -> ClaimView | None: ...

    def health(self) -> HealthView: ...

    def replay(self, run_id: str) -> RunStatus | None: ...
