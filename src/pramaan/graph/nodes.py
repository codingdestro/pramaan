"""Placeholder nodes. They prove the contracts and the graph wiring, not the research."""

from datetime import timedelta
from typing import Any, Literal

from pramaan.domain.models import Admission, Claim, Forecast, Passage, RawItem
from pramaan.graph.state import ResearchState

ADMISSIBLE = frozenset({"exchange_filing", "company_release", "regulated_news"})

CONTROLS: dict[str, tuple[str, ...]] = {
    "exchange_filing": ("tier_allowlist",),
    "company_release": ("tier_allowlist",),
    "regulated_news": ("tier_allowlist",),
    "social": ("quarantine",),
    "user_supplied": ("quarantine",),
}

REASONS: dict[str, str] = {
    "exchange_filing": "Primary exchange disclosure",
    "company_release": "Company release, cross-referenced to a filing",
    "regulated_news": "Regulated outlet, corroboration required for material claims",
    "social": "Unverified social text, cannot support a claim",
    "user_supplied": "User-supplied text, cannot support a claim until verified",
}


def _trace(state: ResearchState, stage: str) -> tuple[str, ...]:
    return state.get("trace", ()) + (stage,)


def intake(state: ResearchState) -> dict[str, Any]:
    kept: list[RawItem] = []
    seen: set[str] = set()
    for item in state.get("items", ()):
        if item.content_hash in seen:
            continue
        seen.add(item.content_hash)
        kept.append(item)
    return {"items": tuple(kept), "trace": _trace(state, "intake")}


def admission(state: ResearchState) -> dict[str, Any]:
    admissions: list[Admission] = []
    for item in state.get("items", ()):
        decision: Literal["admit", "quarantine"] = (
            "admit" if item.tier in ADMISSIBLE else "quarantine"
        )
        admissions.append(
            Admission(
                item_id=item.id,
                tier=item.tier,
                decision=decision,
                controls=CONTROLS[item.tier],
                reasons=(REASONS[item.tier],),
            )
        )
    return {"admissions": tuple(admissions), "trace": _trace(state, "admission")}


def route_after_admission(state: ResearchState) -> Literal["research", "explain"]:
    admitted = {a.item_id for a in state.get("admissions", ()) if a.decision == "admit"}
    return "research" if admitted else "explain"


def research(state: ResearchState) -> dict[str, Any]:
    admitted = {a.item_id for a in state.get("admissions", ()) if a.decision == "admit"}
    claims: list[Claim] = []
    for item in state.get("items", ()):
        if item.id not in admitted:
            continue
        passage = Passage(
            doc_id=item.id,
            char_start=0,
            char_end=len(item.text),
            text=item.text,
            retrieved_at=item.fetched_at,
        )
        claims.append(
            Claim(
                id=f"claim-{item.id}",
                subject=state["symbol"],
                predicate="source_excerpt",
                value=item.text,
                as_of=state["as_of"].date(),
                passages=(passage,),
                status="supported",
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
