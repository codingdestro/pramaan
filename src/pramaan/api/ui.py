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

from pramaan.api.schemas import FeedRequest, RunRequest, RunStatus, VerdictView
from pramaan.api.service import RunService
from pramaan.data.universe import QUICK_PICKS, UNIVERSE
from pramaan.domain.models import (
    AgentView,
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


def _pct(value: float | Decimal | None, digits: int = 1) -> str:
    if value is None:
        return "n/a"
    return f"{float(value) * 100:.{int(digits)}f}%"


def _pts(value: float | Decimal | None, digits: int = 1) -> str:
    if value is None:
        return "n/a"
    return f"{float(value) * 100:+.{int(digits)}f} pts"


def _grade_status(grade: float) -> str:
    if 8 <= grade <= 10:
        return "inside the 8-10 target"
    return "above target" if grade > 10 else "below target"


def _verdict_claim_ids(verdict: VerdictView | None) -> tuple[str, ...]:
    if verdict is None:
        return ()
    seen: dict[str, None] = {}
    for section in verdict.sections:
        for sentence in section.sentences:
            for claim_id in sentence.claim_ids:
                seen.setdefault(claim_id, None)
    return tuple(seen)


def _role_claims(panel: tuple[AgentView, ...]) -> dict[str, tuple[str, ...]]:
    result: dict[str, tuple[str, ...]] = {}
    for view in panel:
        seen: dict[str, None] = {}
        for argument in view.arguments:
            for claim_id in argument.claim_ids:
                seen.setdefault(claim_id, None)
        result[view.role] = tuple(seen)
    return result


TEMPLATES.env.filters["money"] = _money
TEMPLATES.env.filters["count"] = _count
TEMPLATES.env.filters["rupees"] = _rupees
TEMPLATES.env.filters["pct"] = _pct
TEMPLATES.env.filters["pts"] = _pts
TEMPLATES.env.globals["grade_status"] = _grade_status


STAGE_STEPS = (
    ("ingest", "Intake"),
    ("admit", "Gatekeeper"),
    ("scan", "Firewall"),
    ("extract", "Extracting claims"),
    ("verify", "Verifying"),
    ("panel", "Debating"),
    ("judge", "Judging"),
    ("forecast", "Forecasting"),
    ("explain", "Explaining"),
)


@dataclass(frozen=True)
class StageRow:
    label: str
    state: str
    detail: str


@dataclass(frozen=True)
class FlowNode:
    label: str
    count: int
    detail: str
    tone: str
    ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class FlowColumn:
    title: str
    nodes: tuple[FlowNode, ...]


@dataclass(frozen=True)
class FlowRow:
    item: str
    source: str
    gate: str
    used_by: str


@dataclass(frozen=True)
class FlowView:
    columns: tuple[FlowColumn, ...]
    rows: tuple[FlowRow, ...]
    used: int
    blocked: int


def _stage_rows(trace: tuple[TraceEvent, ...], status: str) -> tuple[StageRow, ...]:
    by_stage = {event.stage: event for event in trace}
    completed = set(by_stage)
    next_stage = None
    if status in ("queued", "running"):
        for stage, _ in STAGE_STEPS:
            if stage not in completed:
                next_stage = stage
                break
    rows: list[StageRow] = []
    for stage, label in STAGE_STEPS:
        event = by_stage.get(stage)
        if event is not None:
            detail = f"{event.duration_ms} ms"
            if event.cost_usd:
                detail = f"{detail} · {_money(event.cost_usd)}"
            rows.append(StageRow(label=label, state="done", detail=detail))
        elif status in ("queued", "running") and stage == next_stage:
            rows.append(StageRow(label=label, state="running", detail="working"))
        elif status in ("queued", "running"):
            rows.append(StageRow(label=label, state="pending", detail="waiting"))
        else:
            rows.append(StageRow(label=label, state="pending", detail="not reached"))
    return tuple(rows)


def _flow(run: RunStatus | None, verdict: VerdictView | None) -> FlowView | None:
    if verdict is None:
        return None
    sources: list[FlowNode] = []
    if run is not None and run.sources:
        for source in run.sources:
            sources.append(FlowNode(label=source, count=1, detail="provider", tone="info"))
    if run is not None and run.url is not None:
        sources.append(FlowNode(label="Filing URL", count=1, detail="fetched page", tone="sand"))
    if not sources:
        sources.append(
            FlowNode(
                label="Stored snapshot",
                count=1,
                detail="local filing",
                tone="info",
            )
        )

    admissions = run.admissions if run is not None else ()
    quarantined = run.quarantined if run is not None else ()
    suspicious = run.suspicious if run is not None else ()
    blocked_ids = {admission.item_id for admission in admissions if admission.decision != "admit"}
    blocked_ids.update(quarantined)
    admitted = sum(1 for admission in admissions if admission.decision == "admit")
    gate: list[FlowNode] = []
    if admissions:
        admitted_reasons = tuple(
            dict.fromkeys(
                reason
                for admission in admissions
                if admission.decision == "admit"
                for reason in admission.reasons
            )
        )
        gate.append(
            FlowNode(
                label="Accepted",
                count=admitted,
                detail="; ".join(admitted_reasons[:2]) or "passed admission",
                tone="ok",
            )
        )
    if blocked_ids:
        blocked_reasons = tuple(
            dict.fromkeys(
                reason
                for admission in admissions
                if admission.decision != "admit"
                for reason in admission.reasons
            )
        )
        if not blocked_reasons:
            blocked_reasons = ("document held by the firewall",)
        gate.append(
            FlowNode(
                label="Blocked",
                count=len(blocked_ids),
                detail="; ".join(blocked_reasons[:2]),
                tone="bad",
            )
        )
    if suspicious:
        gate.append(
            FlowNode(
                label="Injection patterns",
                count=len(suspicious),
                detail="; ".join(suspicious[:2]),
                tone="warn",
            )
        )
    if not gate:
        gate.append(
            FlowNode(
                label="No admission rows",
                count=0,
                detail="this run stored no item decisions",
                tone="info",
            )
        )

    claim_ids = _verdict_claim_ids(verdict)
    claim_section: dict[str, str] = {}
    for section in verdict.sections:
        for sentence in section.sentences:
            for claim_id in sentence.claim_ids:
                claim_section.setdefault(claim_id, section.title)
    citations = _role_claims(verdict.panel)
    debate: list[FlowNode] = []
    impact: list[FlowNode] = []
    if verdict.panel:
        cited_any: set[str] = set()
        for role, label, tone, effect in (
            ("bull", "Bull", "ok", "Raises forecast"),
            ("bear", "Bear", "bad", "Lowers forecast"),
            ("risk", "Risk", "warn", "Tempers confidence"),
        ):
            ids = citations.get(role, ())
            if not ids:
                continue
            cited_any.update(ids)
            debate.append(
                FlowNode(label=label, count=len(ids), detail="cited claims", tone=tone, ids=ids)
            )
            impact.append(
                FlowNode(
                    label=effect,
                    count=len(ids),
                    detail=f"{label} citing {len(ids)} claim(s)",
                    tone=tone,
                )
            )
        uncited = tuple(claim_id for claim_id in claim_ids if claim_id not in cited_any)
        if uncited:
            debate.append(
                FlowNode(
                    label="Not cited",
                    count=len(uncited),
                    detail="no analyst used these",
                    tone="info",
                    ids=uncited,
                )
            )
            impact.append(
                FlowNode(
                    label="Context only",
                    count=len(uncited),
                    detail="not used in the forecast",
                    tone="info",
                )
            )
    if not debate:
        debate.append(
            FlowNode(
                label="Judge",
                count=len(claim_ids),
                detail="verdict sentences",
                tone="info",
                ids=claim_ids,
            )
        )
        impact.append(
            FlowNode(
                label="Forecast",
                count=1,
                detail=_pct(verdict.probability),
                tone="sand",
            )
        )

    rows: list[FlowRow] = []
    item_number = 0
    for admission in admissions:
        item_number += 1
        rows.append(
            FlowRow(
                item=f"Item {item_number}",
                source=admission.tier,
                gate=admission.decision,
                used_by="; ".join(admission.reasons),
            )
        )
    for claim_id in claim_ids:
        rows.append(
            FlowRow(
                item="Claim",
                source=claim_section.get(claim_id, "verdict"),
                gate="admitted",
                used_by="verdict",
            )
        )
    for _ in quarantined:
        item_number += 1
        rows.append(
            FlowRow(
                item=f"Item {item_number}",
                source="document",
                gate="quarantined",
                used_by="kept out",
            )
        )

    return FlowView(
        columns=(
            FlowColumn(title="Source", nodes=tuple(sources)),
            FlowColumn(title="Gatekeeper", nodes=tuple(gate)),
            FlowColumn(title="Debate", nodes=tuple(debate)),
            FlowColumn(title="Impact", nodes=tuple(impact)),
        ),
        rows=tuple(rows),
        used=len(claim_ids),
        blocked=len(blocked_ids),
    )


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
    current_pct: float = 0.0
    limit_pct: float = 0.0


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
    run: RunStatus | None = None,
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
        "quick_picks": QUICK_PICKS,
        "universe": UNIVERSE,
        "stages": _stage_rows(run.trace, run.status) if run is not None else (),
        "flow": _flow(run, run.verdict) if run is not None else None,
    }


def _console_response(
    request: Request,
    service: RunService,
    *,
    run: RunStatus | None = None,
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
        run = (
            service.get(str(verdict.run_id))
            if verdict is not None and verdict.run_id is not None
            else None
        )
        diff = (
            service.diff(str(run.id)) if run is not None and run.parent_run_id is not None else None
        )
        return TEMPLATES.TemplateResponse(
            request,
            "verdict.html",
            {
                "verdict": verdict,
                "run": run,
                "diff": diff,
                "symbol": symbol,
                "flow": _flow(run, verdict),
                "stages": _stage_rows(run.trace, run.status) if run is not None else (),
                "quick_picks": QUICK_PICKS,
                "active_page": "verdict",
            },
        )

    @router.get("/console", response_class=HTMLResponse)
    def console(
        request: Request,
        symbol: str = "DEMO.NS",
        provider_mode: str = "snapshot",
    ) -> HTMLResponse:
        mode = provider_mode if provider_mode in ("snapshot", "live") else "snapshot"
        return _console_response(
            request,
            service,
            values=_values(
                symbol=symbol.strip().upper() or "DEMO.NS",
                provider_mode=mode,
            ),
        )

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
            "quick_picks": QUICK_PICKS,
            "stages": _stage_rows(status.trace, status.status),
            "flow": _flow(status, status.verdict),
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
                "quick_picks": QUICK_PICKS,
                "stages": _stage_rows(status.trace, status.status),
                "flow": _flow(status, status.verdict),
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
                    current_pct=weight,
                    limit_pct=limits.max_position * 100,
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
                    current_pct=weight,
                    limit_pct=limits.max_sector * 100,
                )
            )
        drawdown_pct = drawdown(portfolio) * 100
        cash_pct = float(portfolio.cash / portfolio.nav) * 100
        limit_rows.extend(
            (
                LimitRow(
                    name="New position per run",
                    current="0.0%",
                    limit=f"{limits.max_new_position * 100:.0f}%",
                    status="Within limit",
                    limit_pct=limits.max_new_position * 100,
                ),
                LimitRow(
                    name="Turnover per day",
                    current="0.0%",
                    limit=f"{limits.max_turnover * 100:.0f}%",
                    status="Within limit",
                    limit_pct=limits.max_turnover * 100,
                ),
                LimitRow(
                    name="Drawdown",
                    current=f"{drawdown_pct:.1f}%",
                    limit=f"{limits.max_drawdown * 100:.0f}%",
                    status="Breach" if drawdown_pct > limits.max_drawdown * 100 else "Within limit",
                    current_pct=drawdown_pct,
                    limit_pct=limits.max_drawdown * 100,
                ),
                LimitRow(
                    name="Cash buffer",
                    current=f"{cash_pct:.1f}%",
                    limit=f"{limits.cash_buffer * 100:.0f}% minimum",
                    status="Within limit",
                    current_pct=cash_pct,
                    limit_pct=limits.cash_buffer * 100,
                ),
                LimitRow(
                    name="Liquidity",
                    current="0.0%",
                    limit=f"{limits.liquidity_cap * 100:.0f}% of ADV",
                    status="Within limit",
                    limit_pct=limits.liquidity_cap * 100,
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
                "nav": portfolio.nav,
                "cash": portfolio.cash,
                "breaches": sum(1 for row in limit_rows if row.status == "Breach"),
                "worst_loss": min(
                    (row.loss for row in stress_rows),
                    default=Decimal("0"),
                ),
            },
        )

    return router


__all__ = ["create_ui_router"]
