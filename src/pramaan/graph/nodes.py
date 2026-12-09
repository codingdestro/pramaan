"""Placeholder nodes. They prove the contracts and the graph wiring, not the research."""

from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from pramaan.domain.ids import claim_id, document_id, passage_id
from pramaan.domain.models import (
    Claim,
    Forecast,
    Passage,
    RawItem,
    TraceEvent,
    Verification,
)
from pramaan.graph.state import ResearchState
from pramaan.trust import admit, trust_rank


def _trace(state: ResearchState, stage: str) -> tuple[TraceEvent, ...]:
    events = state.get("trace", ())
    event = TraceEvent(
        seq=len(events),
        stage=stage,
        at=datetime.now(UTC),
        duration_ms=0,
        cost_usd=0.0,
    )
    return events + (event,)


def intake(state: ResearchState) -> dict[str, Any]:
    kept: dict[str, RawItem] = {}
    for item in state.get("items", ()):
        existing = kept.get(item.content_hash)
        if existing is None or trust_rank(item.tier) > trust_rank(existing.tier):
            kept[item.content_hash] = item
    return {"items": tuple(kept.values()), "trace": _trace(state, "intake")}


def admission(state: ResearchState) -> dict[str, Any]:
    items = state.get("items", ())
    admissions = tuple(admit(item, primary_items=items) for item in items)
    return {"admissions": admissions, "trace": _trace(state, "admission")}


def route_after_admission(state: ResearchState) -> Literal["research", "explain"]:
    admitted = {a.item_id for a in state.get("admissions", ()) if a.decision == "admit"}
    return "research" if admitted else "explain"


def research(state: ResearchState) -> dict[str, Any]:
    admitted = {a.item_id for a in state.get("admissions", ()) if a.decision == "admit"}
    claims: list[Claim] = []
    for item in state.get("items", ()):
        if item.id not in admitted:
            continue
        doc_id = document_id(item.source, item.url, item.content_hash)
        passage = Passage(
            id=passage_id(doc_id, 0, len(item.text)),
            doc_id=doc_id,
            char_start=0,
            char_end=len(item.text),
            text=item.text,
        )
        claims.append(
            Claim(
                id=claim_id(state["run_id"], doc_id, 0, "source_excerpt"),
                subject=state["symbol"],
                predicate="source_excerpt",
                value=item.text,
                as_of=state["as_of"].date(),
                tier=item.tier,
                passages=(passage,),
                status="supported",
                verification=Verification(
                    method="span",
                    score=1.0,
                    checked_at=item.fetched_at,
                    notes=("exact excerpt",),
                ),
            )
        )
    return {"claims": tuple(claims), "trace": _trace(state, "research")}


def forecast(state: ResearchState) -> dict[str, Any]:
    claims = state.get("claims", ())
    if not claims:
        return {
            "forecast": None,
            "trace": _trace(state, "forecast"),
        }
    as_of = state["as_of"]
    result = Forecast(
        question=f"Will {state['symbol']} outperform NIFTY 50 over 4 weeks?",
        resolution_rule=(
            "NSE adjusted close on the horizon date versus the start date. "
            "Equal returns resolve NO."
        ),
        horizon_end=as_of.date() + timedelta(days=28),
        probability=0.55,
        base_rate=0.5,
        evidence=tuple(c.id for c in claims),
        as_of=as_of,
    )
    return {"forecast": result, "trace": _trace(state, "forecast")}


def explain(state: ResearchState) -> dict[str, Any]:
    forecast = state.get("forecast")
    if forecast is not None:
        verdict = (
            f"Stub forecast for {state['symbol']}: {forecast.probability:.0%} chance to beat "
            f"NIFTY 50 by {forecast.horizon_end.isoformat()}. "
            "Paper portfolio only, not investment advice."
        )
    else:
        quarantined = sum(1 for a in state.get("admissions", ()) if a.decision == "quarantine")
        verdict = (
            f"insufficient evidence for {state['symbol']}. "
            f"{quarantined} item(s) quarantined for verification."
        )
    return {"verdict": verdict, "trace": _trace(state, "explain")}


__all__ = [
    "admission",
    "explain",
    "forecast",
    "intake",
    "research",
    "route_after_admission",
]
