"""Judge synthesis of analyst views into a thesis."""

import json
from collections.abc import Sequence

from pydantic import ValidationError

from pramaan.agents.base import ChatInvoker
from pramaan.config import Settings
from pramaan.domain.models import AgentView, Argument, EvidenceBundle, Thesis
from pramaan.llm.client import build_chat_model
from pramaan.llm.registry import MODELS
from pramaan.observability.metered import MeteredChatModel
from pramaan.observability.usage import UsageLedger
from pramaan.util.json import parse_json_object


class JudgeError(RuntimeError):
    pass


def _views_disagree(views: Sequence[AgentView]) -> bool:
    stances = {view.stance for view in views}
    return "positive" in stances and "negative" in stances


class Judge:
    def __init__(self, model: ChatInvoker) -> None:
        self._model = model

    def run(
        self, bundle: EvidenceBundle, views: Sequence[AgentView], *, retries: int = 1
    ) -> Thesis:
        prompt = self._prompt(bundle, views)
        last_error: Exception | None = None
        for _ in range(retries + 1):
            response = self._model.invoke(prompt)
            try:
                payload = parse_json_object(str(response.content))
            except ValueError as exc:
                last_error = exc
                continue
            if not payload:
                return self._fallback(bundle, views)
            try:
                return self._parse(bundle, views, str(response.content))
            except (ValidationError, ValueError, JudgeError) as exc:
                last_error = exc
        raise JudgeError(f"judge returned an invalid thesis: {last_error}")

    def _fallback(self, bundle: EvidenceBundle, views: Sequence[AgentView]) -> Thesis:
        claims = list(bundle.claims)
        if not claims:
            raise JudgeError("no claims to build a fallback thesis")
        drivers = tuple(
            Argument(
                text=(
                    f"{claim.predicate} is {claim.value}{' ' + claim.unit if claim.unit else ''}."
                ),
                claim_ids=(claim.id,),
                kind="thesis",
            )
            for claim in claims[:3]
        )
        dissent = (
            (
                Argument(
                    text="The analyst views disagree on this evidence.",
                    claim_ids=(claims[-1].id,),
                    kind="counter",
                ),
            )
            if _views_disagree(views)
            else ()
        )
        return Thesis(
            statement="The evidence supports a cautious view.",
            drivers=drivers,
            dissent=dissent,
            what_would_change_mind=("A primary filing that resolves the open questions.",),
            evidence_gaps=("Template fallback: the judge returned an empty response.",),
            claim_ids=tuple(claim.id for claim in claims),
        )

    def _parse(self, bundle: EvidenceBundle, views: Sequence[AgentView], text: str) -> Thesis:
        payload = parse_json_object(text)
        thesis = Thesis.model_validate(payload)
        claim_ids = {claim.id for claim in bundle.claims}
        if not set(thesis.claim_ids) <= claim_ids:
            raise JudgeError("thesis cites a claim outside the bundle")
        if not thesis.drivers:
            raise JudgeError("thesis needs at least one driver")
        for argument in (*thesis.drivers, *thesis.dissent):
            if not set(argument.claim_ids) <= claim_ids:
                raise JudgeError("argument cites a claim outside the bundle")
        if _views_disagree(views) and not thesis.dissent:
            raise JudgeError("dissent required when views disagree")
        return thesis

    def _prompt(self, bundle: EvidenceBundle, views: Sequence[AgentView]) -> str:
        evidence = json.dumps(bundle.model_dump(mode="json"), separators=(",", ":"))
        opinions = json.dumps(
            [view.model_dump(mode="json") for view in views], separators=(",", ":")
        )
        return (
            f"You are the judge for {bundle.symbol}. "
            f"Evidence bundle: {evidence}\n"
            f"Analyst views: {opinions}\n"
            "Write one thesis. Drivers must cite claim ids from the bundle. "
            "Keep each driver and dissent in one plain-language sentence under 18 words. "
            "Never return an empty object. If evidence is weak, say so in evidence_gaps. "
            "Preserve the strongest disagreement in dissent. Return one JSON object "
            "and nothing else, matching: "
            '{"statement":"...","drivers":[{"text":"...","claim_ids":["clm_..."],'
            '"kind":"thesis"}],"dissent":[{"text":"...","claim_ids":["clm_..."],'
            '"kind":"counter"}],"what_would_change_mind":["..."],'
            '"evidence_gaps":["..."],"claim_ids":["clm_..."]}'
        )


def build_judge(ledger: UsageLedger | None = None) -> Judge:
    if ledger is None:
        return Judge(build_chat_model("judge"))
    settings = Settings()
    return Judge(
        MeteredChatModel(
            build_chat_model("judge", settings),
            stage="judge",
            model_name=(settings.cheap_model if settings.cheap_mode else MODELS["judge"].model),
            ledger=ledger,
        )
    )
