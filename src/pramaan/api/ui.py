"""Jinja and HTMX surfaces."""

import math
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import cast, get_args

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError

from pramaan.api.schemas import FeedRequest, RunRequest
from pramaan.api.service import RunService
from pramaan.domain.models import (
    Portfolio,
    Position,
    TraceEvent,
    TrustTier,
)
from pramaan.llm.prices import PriceBook
from pramaan.risk import RiskLimits, drawdown, stress_suite

TEMPLATES = Jinja2Templates(directory=Path(__file__).parent / "templates")
TIERS = get_args(TrustTier)


@dataclass(frozen=True)
class StageCostRow:
    stage: str
    events: int
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int
    cost_usd: float
    p50_ms: int
    p95_ms: int


@dataclass(frozen=True)
class RunCostRow:
    id: str
    symbol: str
    status: str
    probability: float | None
    tokens: int
    cost_usd: float
    duration_ms: int
    replay: bool


def _percentile(values: list[int], p: int) -> int:
    if not values:
        return 0
    ordered = sorted(values)
    index = min(
        len(ordered) - 1,
        max(0, math.ceil(p / 100 * len(ordered)) - 1),
    )
    return ordered[index]


def create_ui_router(service: RunService) -> APIRouter:
    router = APIRouter()

    @router.get("/", response_class=HTMLResponse)
    def verdict_page(request: Request, symbol: str = "DEMO.NS") -> HTMLResponse:
        verdict = service.latest_verdict(symbol)
        return TEMPLATES.TemplateResponse(
            request, "verdict.html", {"verdict": verdict, "symbol": symbol}
        )

    @router.get("/console", response_class=HTMLResponse)
    def console(request: Request) -> HTMLResponse:
        return TEMPLATES.TemplateResponse(
            request,
            "console.html",
            {"tiers": TIERS, "symbol": "DEMO.NS"},
        )

    @router.post("/console/run", response_class=HTMLResponse)
    def console_run(
        request: Request,
        symbol: str = Form("DEMO.NS"),
        item: str = Form(""),
        tier: str = Form("user_supplied"),
        source: str = Form("console"),
    ) -> HTMLResponse:
        try:
            run_request = RunRequest(
                symbol=symbol,
                item=item or None,
                tier=cast(TrustTier, tier),
                source=source,
            )
        except ValidationError as exc:
            return TEMPLATES.TemplateResponse(
                request,
                "partials/missing.html",
                {"message": str(exc)},
                status_code=422,
            )
        status = service.start(run_request)
        return TEMPLATES.TemplateResponse(
            request,
            "partials/run.html",
            {"run": status, "tiers": TIERS},
        )

    @router.get("/console/run/{run_id}", response_class=HTMLResponse)
    def console_status(request: Request, run_id: str) -> HTMLResponse:
        status = service.get(run_id)
        if status is None:
            return TEMPLATES.TemplateResponse(
                request,
                "partials/missing.html",
                {"message": "Run not found."},
                status_code=404,
            )
        return TEMPLATES.TemplateResponse(
            request,
            "partials/run.html",
            {"run": status, "tiers": TIERS},
        )

    @router.post("/console/feed/{run_id}", response_class=HTMLResponse)
    def console_feed(
        request: Request,
        run_id: str,
        item: str = Form(...),
        tier: str = Form("user_supplied"),
        source: str = Form("console"),
    ) -> HTMLResponse:
        try:
            feed_request = FeedRequest(item=item, tier=cast(TrustTier, tier), source=source)
        except ValidationError as exc:
            return TEMPLATES.TemplateResponse(
                request,
                "partials/missing.html",
                {"message": str(exc)},
                status_code=422,
            )
        status = service.feed(run_id, feed_request)
        if status is None:
            return TEMPLATES.TemplateResponse(
                request,
                "partials/missing.html",
                {"message": "Run not found."},
                status_code=404,
            )
        return TEMPLATES.TemplateResponse(
            request,
            "partials/run.html",
            {"run": status, "tiers": TIERS},
        )

    @router.get("/console/diff/{run_id}", response_class=HTMLResponse)
    def console_diff(request: Request, run_id: str) -> HTMLResponse:
        diff = service.diff(run_id)
        return TEMPLATES.TemplateResponse(
            request,
            "partials/diff.html",
            {"diff": diff},
        )

    @router.get("/evidence/{claim_id}", response_class=HTMLResponse)
    def evidence(request: Request, claim_id: str) -> HTMLResponse:
        claim = service.claim(claim_id)
        return TEMPLATES.TemplateResponse(
            request,
            "partials/evidence.html",
            {"claim": claim},
        )

    @router.get("/cost", response_class=HTMLResponse)
    def cost(request: Request) -> HTMLResponse:
        completed = tuple(run for run in service.runs() if run.status == "done" and run.trace)
        stage_events: dict[str, list[TraceEvent]] = {}
        for run in completed:
            for event in run.trace:
                stage_events.setdefault(event.stage, []).append(event)
        breakdown = tuple(
            StageCostRow(
                stage=stage,
                events=len(events),
                input_tokens=sum(event.input_tokens for event in events),
                output_tokens=sum(event.output_tokens for event in events),
                cache_read_tokens=sum(event.cache_read_tokens for event in events),
                cost_usd=sum(event.cost_usd for event in events),
                p50_ms=_percentile([event.duration_ms for event in events], 50),
                p95_ms=_percentile([event.duration_ms for event in events], 95),
            )
            for stage, events in sorted(stage_events.items())
        )
        run_rows = tuple(
            RunCostRow(
                id=str(run.id),
                symbol=str(run.symbol),
                status=run.status,
                probability=(run.verdict.probability if run.verdict else None),
                tokens=sum(event.input_tokens + event.output_tokens for event in run.trace),
                cost_usd=sum(event.cost_usd for event in run.trace),
                duration_ms=sum(event.duration_ms for event in run.trace),
                replay=run.replay,
            )
            for run in completed
        )
        durations = [row.duration_ms for row in run_rows]
        try:
            source = PriceBook.load().source
        except (OSError, ValueError):
            source = "unavailable"
        return TEMPLATES.TemplateResponse(
            request,
            "cost.html",
            {
                "n": len(completed),
                "total_cost": sum(row.cost_usd for row in run_rows),
                "total_tokens": sum(row.tokens for row in run_rows),
                "p50_ms": _percentile(durations, 50),
                "p95_ms": _percentile(durations, 95),
                "breakdown": breakdown,
                "runs": run_rows,
                "price_source": source,
            },
        )

    @router.get("/risk", response_class=HTMLResponse)
    def risk(request: Request) -> HTMLResponse:
        portfolio = Portfolio(
            cash=Decimal("40000"),
            positions=(
                Position(
                    symbol="DEMO.NS",
                    quantity=300,
                    avg_price=Decimal("100"),
                    sector="technology",
                ),
                Position(
                    symbol="BANK.NS",
                    quantity=300,
                    avg_price=Decimal("100"),
                    sector="financials",
                ),
            ),
            nav=Decimal("100000"),
            peak_nav=Decimal("100000"),
        )
        prices = {position.symbol: position.avg_price for position in portfolio.positions}
        return TEMPLATES.TemplateResponse(
            request,
            "risk.html",
            {
                "limits": RiskLimits(),
                "results": stress_suite(portfolio, prices),
                "drawdown_pct": drawdown(portfolio),
            },
        )

    return router


__all__ = ["create_ui_router"]
