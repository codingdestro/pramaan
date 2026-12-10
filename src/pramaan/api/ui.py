"""Jinja and HTMX surfaces."""

import math
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Literal, cast

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pydantic import HttpUrl, ValidationError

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


@dataclass(frozen=True)
class TierOption:
    value: str
    label: str
    description: str


TIER_OPTIONS = (
    TierOption(
        "exchange_filing",
        "Exchange filing",
        "Filed with an exchange. Highest trust.",
    ),
    TierOption("company_release", "Company release", "Company communication."),
    TierOption("regulated_news", "Regulated news", "Licensed news source."),
    TierOption("social", "Social", "Unverified public post. Lowest trust."),
    TierOption("user_supplied", "User supplied", "Pasted by the operator. Default."),
)

TEMPLATES = Jinja2Templates(directory=Path(__file__).parent / "templates")


def _money(value: float | Decimal | None) -> str:
    if value is None:
        return "n/a"
    amount = float(value)
    if amount == 0:
        return "$0"
    if abs(amount) < 0.01:
        return f"${amount:.6f}"
    return f"${amount:,.4f}"


def _count(value: int | float) -> str:
    return f"{int(value):,}"


def _rupees(value: float | Decimal) -> str:
    return f"₹{int(float(value)):,}"


TEMPLATES.env.filters["money"] = _money
TEMPLATES.env.filters["count"] = _count
TEMPLATES.env.filters["rupees"] = _rupees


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


@dataclass(frozen=True)
class LimitRow:
    name: str
    current: str
    limit: str
    status: str


@dataclass(frozen=True)
class StressRow:
    name: str
    loss: Decimal
    loss_pct: float
    nav_after: Decimal


STRESS_LABELS = {
    "index:-10%": "Index falls 10%",
    "sector:financials": "Financials fall 5%",
    "sector:tech": "Technology falls 15%",
    "name:DEMO.NS": "DEMO.NS falls 20%",
    "liquidity:-3%": "Liquidity shock, 3%",
    "correlation:-8%": "Correlation shock, 8%",
}

FIELD_MESSAGES = {
    "symbol": "Symbol must look like DEMO.NS.",
    "tier": "Choose a tier from the list.",
    "item": "Add a short item, or leave it empty.",
    "base_rate": "Base rate must be between 0 and 1.",
    "base_rate_n": "Resolved questions must be 0 or more.",
    "horizon_days": "Horizon must be between 7 and 365 days.",
    "provider_mode": "Choose a data source.",
    "url": "Enter a full http or https URL.",
}


def _percentile(values: list[int], p: int) -> int:
    if not values:
        return 0
    ordered = sorted(values)
    index = min(
        len(ordered) - 1,
        max(0, math.ceil(p / 100 * len(ordered)) - 1),
    )
    return ordered[index]


def _values(
    *,
    symbol: str = "DEMO.NS",
    item: str = "",
    tier: str = "user_supplied",
    base_rate: str = "",
    base_rate_n: str = "",
    horizon_days: str = "28",
    provider_mode: str = "snapshot",
    url: str = "",
) -> dict[str, str]:
    return {
        "symbol": symbol,
        "item": item,
        "tier": tier,
        "base_rate": base_rate,
        "base_rate_n": base_rate_n,
        "horizon_days": horizon_days,
        "provider_mode": provider_mode,
        "url": url,
    }


def _validation_errors(exc: ValidationError) -> dict[str, str]:
    errors: dict[str, str] = {}
    for error in exc.errors():
        location = error.get("loc") or ("form",)
        field = str(location[0])
        errors.setdefault(field, FIELD_MESSAGES.get(field, "Check this field."))
    return errors


def _console_context(
    service: RunService,
    *,
    run: object | None = None,
    errors: dict[str, str] | None = None,
    values: dict[str, str] | None = None,
    feed_values: dict[str, str] | None = None,
) -> dict[str, object]:
    recent = tuple(reversed(service.runs()))[:8]
    return {
        "tiers": TIER_OPTIONS,
        "run": run,
        "errors": errors or {},
        "values": values or _values(),
        "feed_values": feed_values or {},
        "runs": recent,
        "oob": False,
        "active_page": "console",
    }


def _console_response(
    request: Request,
    service: RunService,
    *,
    run: object | None = None,
    errors: dict[str, str] | None = None,
    values: dict[str, str] | None = None,
    feed_values: dict[str, str] | None = None,
    status_code: int = 200,
) -> HTMLResponse:
    return TEMPLATES.TemplateResponse(
        request,
        "console.html",
        _console_context(
            service,
            run=run,
            errors=errors,
            values=values,
            feed_values=feed_values,
        ),
        status_code=status_code,
    )


def _error_response(request: Request, message: str, status_code: int) -> HTMLResponse:
    return TEMPLATES.TemplateResponse(
        request,
        "error.html",
        {"message": message},
        status_code=status_code,
    )


def create_ui_router(service: RunService) -> APIRouter:
    router = APIRouter()

    @router.get("/", response_class=HTMLResponse)
    def verdict_page(request: Request, symbol: str = "DEMO.NS") -> HTMLResponse:
        verdict = service.latest_verdict(symbol)
        return TEMPLATES.TemplateResponse(
            request,
            "verdict.html",
            {"verdict": verdict, "symbol": symbol, "active_page": "verdict"},
        )

    @router.get("/console", response_class=HTMLResponse)
    def console(request: Request) -> HTMLResponse:
        return _console_response(request, service)

    @router.post("/console/run", response_class=HTMLResponse)
    def console_run(
        request: Request,
        symbol: str = Form("DEMO.NS"),
        item: str = Form(""),
        tier: str = Form("user_supplied"),
        provider_mode: str = Form("snapshot"),
        url: str = Form(""),
        base_rate: str = Form(""),
        base_rate_n: str = Form(""),
        horizon_days: str = Form("28"),
    ) -> HTMLResponse:
        symbol = symbol.strip().upper()
        url_text = url.strip()
        base_rate_text = base_rate.strip()
        base_rate_n_text = base_rate_n.strip()
        horizon_text = horizon_days.strip() or "28"
        values = _values(
            symbol=symbol,
            item=item,
            tier=tier,
            base_rate=base_rate_text,
            base_rate_n=base_rate_n_text,
            horizon_days=horizon_text,
            provider_mode=provider_mode,
            url=url_text,
        )
        errors: dict[str, str] = {}
        try:
            rate = float(base_rate_text) if base_rate_text else 0.5
        except ValueError:
            rate = 0.5
            errors["base_rate"] = FIELD_MESSAGES["base_rate"]
        if not errors.get("base_rate") and not 0 < rate < 1:
            errors["base_rate"] = FIELD_MESSAGES["base_rate"]
        try:
            resolved = int(base_rate_n_text) if base_rate_n_text else 0
        except ValueError:
            resolved = 0
            errors["base_rate_n"] = FIELD_MESSAGES["base_rate_n"]
        if not errors.get("base_rate_n") and resolved < 0:
            errors["base_rate_n"] = FIELD_MESSAGES["base_rate_n"]
        if resolved > 0 and not base_rate_text:
            errors["base_rate"] = "Enter a base rate or set n to 0."
        try:
            horizon = int(horizon_text)
        except ValueError:
            horizon = 28
            errors["horizon_days"] = FIELD_MESSAGES["horizon_days"]
        if not errors.get("horizon_days") and not 7 <= horizon <= 365:
            errors["horizon_days"] = FIELD_MESSAGES["horizon_days"]
        if provider_mode not in ("snapshot", "live"):
            errors["provider_mode"] = FIELD_MESSAGES["provider_mode"]
        if errors:
            return _console_response(
                request,
                service,
                errors=errors,
                values=values,
                status_code=422,
            )
        try:
            run_request = RunRequest(
                symbol=symbol,
                item=item or None,
                tier=cast(TrustTier, tier),
                source="console",
                base_rate=rate,
                base_rate_n=resolved,
                horizon_days=horizon,
                provider_mode=cast(Literal["snapshot", "live"], provider_mode),
                url=cast(HttpUrl | None, url_text or None),
            )
        except ValidationError as exc:
            return _console_response(
                request,
                service,
                errors=_validation_errors(exc),
                values=values,
                status_code=422,
            )
        status = service.start(run_request)
        return _console_response(request, service, run=status, values=values)

    @router.get("/console/run/{run_id}", response_class=HTMLResponse)
    def console_status(request: Request, run_id: str) -> HTMLResponse:
        status = service.get(run_id)
        htmx = bool(request.headers.get("HX-Request"))
        if status is None:
            if htmx:
                return TEMPLATES.TemplateResponse(
                    request,
                    "partials/missing.html",
                    {"message": "Run not found."},
                    status_code=404,
                )
            return _error_response(request, "Run not found.", 404)
        context = {
            "run": status,
            "tiers": TIER_OPTIONS,
            "oob": htmx,
            "feed_values": {},
            "active_page": "console",
        }
        template = "partials/run.html" if htmx else "run.html"
        return TEMPLATES.TemplateResponse(request, template, context)

    @router.get("/console/runs/{run_id}", response_class=HTMLResponse)
    def run_page(request: Request, run_id: str) -> HTMLResponse:
        status = service.get(run_id)
        if status is None:
            return _error_response(request, "Run not found.", 404)
        return TEMPLATES.TemplateResponse(
            request,
            "run.html",
            {
                "run": status,
                "tiers": TIER_OPTIONS,
                "oob": False,
                "feed_values": {},
                "active_page": "console",
            },
        )

    @router.post("/console/feed/{run_id}", response_class=HTMLResponse)
    def console_feed(
        request: Request,
        run_id: str,
        item: str = Form(...),
        tier: str = Form("user_supplied"),
        source: str = Form("console"),
    ) -> HTMLResponse:
        parent = service.get(run_id)
        if parent is None:
            return _error_response(request, "Run not found.", 404)
        try:
            feed_request = FeedRequest(
                item=item,
                tier=cast(TrustTier, tier),
                source=source,
            )
        except ValidationError as exc:
            return _console_response(
                request,
                service,
                run=parent,
                errors=_validation_errors(exc),
                values=_values(),
                feed_values={"item": item, "tier": tier},
                status_code=422,
            )
        status = service.feed(run_id, feed_request)
        if status is None:
            return _error_response(request, "Run not found.", 404)
        return _console_response(request, service, run=status)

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
        htmx = bool(request.headers.get("HX-Request"))
        if claim is None:
            if htmx:
                return TEMPLATES.TemplateResponse(
                    request,
                    "partials/missing.html",
                    {"message": "Evidence not found."},
                    status_code=404,
                )
            return _error_response(request, "Evidence not found.", 404)
        if htmx:
            return TEMPLATES.TemplateResponse(
                request,
                "partials/evidence.html",
                {"claim": claim},
            )
        return TEMPLATES.TemplateResponse(
            request,
            "evidence.html",
            {"claim": claim, "active_page": "verdict"},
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
            if any(
                event.input_tokens
                or event.output_tokens
                or event.cache_read_tokens
                or event.cost_usd
                for event in events
            )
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
                "active_page": "cost",
            },
        )

    @router.get("/risk", response_class=HTMLResponse)
    def risk(request: Request) -> HTMLResponse:
        limits = RiskLimits()
        portfolio = Portfolio(
            cash=Decimal("40000"),
            positions=(
                Position(
                    symbol="DEMO.NS",
                    quantity=300,
                    avg_price=Decimal("100"),
                    sector="tech",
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
        limit_rows: list[LimitRow] = []
        for position in portfolio.positions:
            weight = float(Decimal(position.quantity) * position.avg_price / portfolio.nav) * 100
            limit_rows.append(
                LimitRow(
                    name=f"Position {position.symbol}",
                    current=f"{weight:.1f}%",
                    limit=f"{limits.max_position * 100:.0f}%",
                    status="Breach" if weight > limits.max_position * 100 else "Within limit",
                )
            )
        sectors: dict[str, Decimal] = {}
        for position in portfolio.positions:
            sectors[position.sector] = (
                sectors.get(position.sector, Decimal("0"))
                + Decimal(position.quantity) * position.avg_price
            )
        for sector, value in sorted(sectors.items()):
            weight = float(value / portfolio.nav) * 100
            limit_rows.append(
                LimitRow(
                    name=f"Sector {sector}",
                    current=f"{weight:.1f}%",
                    limit=f"{limits.max_sector * 100:.0f}%",
                    status="Breach" if weight > limits.max_sector * 100 else "Within limit",
                )
            )
        drawdown_pct = drawdown(portfolio) * 100
        limit_rows.extend(
            (
                LimitRow(
                    name="New position per run",
                    current="0.0%",
                    limit=f"{limits.max_new_position * 100:.0f}%",
                    status="Within limit",
                ),
                LimitRow(
                    name="Turnover per day",
                    current="0.0%",
                    limit=f"{limits.max_turnover * 100:.0f}%",
                    status="Within limit",
                ),
                LimitRow(
                    name="Drawdown",
                    current=f"{drawdown_pct:.1f}%",
                    limit=f"{limits.max_drawdown * 100:.0f}%",
                    status="Breach" if drawdown_pct > limits.max_drawdown * 100 else "Within limit",
                ),
                LimitRow(
                    name="Cash buffer",
                    current=f"{float(portfolio.cash / portfolio.nav) * 100:.1f}%",
                    limit=f"{limits.cash_buffer * 100:.0f}% minimum",
                    status="Within limit",
                ),
                LimitRow(
                    name="Liquidity",
                    current="0.0%",
                    limit=f"{limits.liquidity_cap * 100:.0f}% of ADV",
                    status="Within limit",
                ),
            )
        )
        stress_rows = tuple(
            StressRow(
                name=STRESS_LABELS.get(result.name, result.name),
                loss=result.loss,
                loss_pct=result.loss_pct,
                nav_after=result.nav_after,
            )
            for result in stress_suite(portfolio, prices)
        )
        return TEMPLATES.TemplateResponse(
            request,
            "risk.html",
            {
                "limit_rows": tuple(limit_rows),
                "stress_rows": stress_rows,
                "drawdown_pct": drawdown_pct,
                "as_of": datetime.now(UTC).date().isoformat(),
                "active_page": "risk",
            },
        )

    return router


__all__ = ["create_ui_router"]
