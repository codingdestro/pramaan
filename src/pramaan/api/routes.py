"""HTTP routes for runs, evidence and health."""

from fastapi import APIRouter, HTTPException

from pramaan.api.schemas import (
    ClaimView,
    DiffView,
    FeedRequest,
    HealthView,
    RunRequest,
    RunStatus,
    VerdictView,
)
from pramaan.api.service import RunService
from pramaan.domain.models import ClaimId, Symbol


def _found[T](value: T | None, detail: str) -> T:
    if value is None:
        raise HTTPException(status_code=404, detail=detail)
    return value


def create_router(service: RunService) -> APIRouter:
    router = APIRouter()

    @router.post("/runs", response_model=RunStatus, status_code=202)
    def start_run(request: RunRequest) -> RunStatus:
        return service.start(request)

    @router.get("/runs/{run_id}", response_model=RunStatus)
    def get_run(run_id: str) -> RunStatus:
        return _found(service.get(run_id), "run not found")

    @router.post("/runs/{run_id}/feed", response_model=RunStatus, status_code=202)
    def feed_run(run_id: str, request: FeedRequest) -> RunStatus:
        return _found(service.feed(run_id, request), "run not found")

    @router.get("/runs/{run_id}/diff", response_model=DiffView)
    def diff_run(run_id: str) -> DiffView:
        return _found(service.diff(run_id), "no parent run")

    @router.get("/symbols/{symbol}/verdict", response_model=VerdictView)
    def latest_verdict(symbol: Symbol) -> VerdictView:
        return _found(service.latest_verdict(symbol), "no verdict")

    @router.get("/claims/{claim_id}", response_model=ClaimView)
    def get_claim(claim_id: ClaimId) -> ClaimView:
        return _found(service.claim(claim_id), "claim not found")

    @router.get("/health", response_model=HealthView)
    def health() -> HealthView:
        return service.health()

    @router.post("/runs/{run_id}/replay", response_model=RunStatus)
    def replay_run(run_id: str) -> RunStatus:
        return _found(service.replay(run_id), "run not found")

    return router


__all__ = ["create_router"]
