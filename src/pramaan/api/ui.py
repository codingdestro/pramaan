"""Jinja and HTMX surfaces."""

from decimal import Decimal
from pathlib import Path
from typing import cast, get_args

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError

from pramaan.api.schemas import FeedRequest, RunRequest
from pramaan.api.service import RunService
from pramaan.domain.models import Portfolio, Position, TrustTier
from pramaan.risk import RiskLimits, drawdown, stress_suite

TEMPLATES = Jinja2Templates(directory=Path(__file__).parent / "templates")
TIERS = get_args(TrustTier)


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
