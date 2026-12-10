"""Analyst panel with structured, evidence-grounded views."""

import json
from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor
from typing import Literal

from pydantic import ValidationError

from pramaan.agents.base import ChatInvoker
from pramaan.config import Settings
from pramaan.domain.models import AgentView, Argument, EvidenceBundle
from pramaan.llm.client import build_chat_model
from pramaan.llm.registry import MODELS
from pramaan.observability.metered import MeteredChatModel
from pramaan.observability.usage import UsageLedger
from pramaan.util.json import parse_json_object

AnalystRole = Literal["bull", "bear", "risk"]
ROLES: tuple[AnalystRole, ...] = ("bull", "bear", "risk")
STANCE_BY_ROLE: dict[AnalystRole, Literal["positive", "negative", "cautious"]] = {
    "bull": "positive",
    "bear": "negative",
    "risk": "cautious",
}
KIND_BY_ROLE: dict[AnalystRole, Literal["thesis", "counter", "risk"]] = {
    "bull": "thesis",
    "bear": "counter",
    "risk": "risk",
}

ROLE_BRIEFS: dict[AnalystRole, str] = {
    "bull": "Argue the strongest evidence-backed positive case. Stance positive.",
    "bear": "Argue the strongest evidence-backed counter-case. Stance negative.",
    "risk": (
        "Name what could break the thesis, including event, liquidity and sector "
        "risk. Stance cautious."
    ),
}


class AnalystError(RuntimeError):
    pass


class AnalystPanel:
    def __init__(self, models: Mapping[AnalystRole, ChatInvoker]) -> None:
        self._models = dict(models)

    def run(self, bundle: EvidenceBundle, *, retries: int = 1) -> tuple[AgentView, ...]:
        with ThreadPoolExecutor(max_workers=len(ROLES)) as pool:
            futures = {role: pool.submit(self._view, role, bundle, retries) for role in ROLES}
            return tuple(futures[role].result() for role in ROLES)

    def _view(self, role: AnalystRole, bundle: EvidenceBundle, retries: int) -> AgentView:
        model: ChatInvoker = self._models[role]
        prompt = self._prompt(role, bundle)
        last_error: Exception | None = None
        empty_response = False
        for _ in range(retries + 1):
            response = model.invoke(prompt)
            text = str(response.content)
            try:
                payload = parse_json_object(text)
            except ValueError as exc:
                last_error = exc
                empty_response = False
                continue
            if not payload:
                last_error = AnalystError("empty response")
                empty_response = True
                continue
            empty_response = False
            try:
                return self._parse(role, bundle, text)
            except (ValidationError, ValueError, AnalystError) as exc:
                last_error = exc
        if empty_response and bundle.claims:
            return self._fallback(role, bundle)
        raise AnalystError(f"{role} analyst returned an invalid view: {last_error}")

    def _fallback(self, role: AnalystRole, bundle: EvidenceBundle) -> AgentView:
        claim = bundle.claims[0]
        unit = f" {claim.unit}" if claim.unit else ""
        stance = STANCE_BY_ROLE[role]
        kind = KIND_BY_ROLE[role]
        return AgentView(
            role=role,
            stance=stance,
            arguments=(
                Argument(
                    text=f"{claim.predicate.replace('_', ' ')} is {claim.value}{unit}.",
                    claim_ids=(claim.id,),
                    kind=kind,
                ),
            ),
            assumptions=(),
            open_questions=(),
            confidence=0.5,
        )

    def _parse(self, role: AnalystRole, bundle: EvidenceBundle, text: str) -> AgentView:
        payload = parse_json_object(text)
        view = AgentView.model_validate(payload)
        if view.role != role:
            raise AnalystError(f"expected role {role}, got {view.role}")
        if not view.arguments:
            raise AnalystError("a view needs at least one argument")
        claim_ids = {claim.id for claim in bundle.claims}
        for argument in view.arguments:
            if not set(argument.claim_ids) <= claim_ids:
                raise AnalystError("argument cites a claim outside the bundle")
        return view

    def _prompt(self, role: AnalystRole, bundle: EvidenceBundle) -> str:
        evidence = json.dumps(bundle.model_dump(mode="json"), separators=(",", ":"))
        return (
            f"You are the {role} analyst for {bundle.symbol}. "
            f"{ROLE_BRIEFS[role]} "
            f"Evidence bundle: {evidence}\n"
            "Use only the evidence. Every argument must cite at least one claim id "
            "from the bundle. Return one JSON object and nothing else, matching: "
            f'{{"role":"{role}","stance":"positive|negative|cautious",'
            '"arguments":[{"text":"...","claim_ids":["clm_..."],'
            '"kind":"thesis|counter|risk"}],"assumptions":["..."],'
            '"open_questions":["..."],"confidence":0.0}'
        )


def build_analyst_panel(ledger: UsageLedger | None = None) -> AnalystPanel:
    if ledger is None:
        return AnalystPanel({role: build_chat_model(role) for role in ROLES})
    settings = Settings()
    return AnalystPanel(
        {
            role: MeteredChatModel(
                build_chat_model(role, settings),
                stage=role,
                model_name=(settings.cheap_model if settings.cheap_mode else MODELS[role].model),
                ledger=ledger,
            )
            for role in ROLES
        }
    )
