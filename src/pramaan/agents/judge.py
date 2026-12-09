"""Judge synthesis of analyst views into a thesis."""

import json
from collections.abc import Sequence

from langchain_core.language_models import BaseChatModel
from pydantic import ValidationError

from pramaan.domain.models import AgentView, EvidenceBundle, Thesis
from pramaan.llm.client import build_chat_model
from pramaan.util.json import parse_json_object


class JudgeError(RuntimeError):
    pass


def _views_disagree(views: Sequence[AgentView]) -> bool:
    stances = {view.stance for view in views}
    return "positive" in stances and "negative" in stances


class Judge:
    def __init__(self, model: BaseChatModel) -> None:
        self._model = model

    def run(
        self, bundle: EvidenceBundle, views: Sequence[AgentView], *, retries: int = 1
    ) -> Thesis:
        prompt = self._prompt(bundle, views)
        last_error: Exception | None = None
        for _ in range(retries + 1):
            response = self._model.invoke(prompt)
            try:
                return self._parse(bundle, views, str(response.content))
            except (ValidationError, ValueError, JudgeError) as exc:
                last_error = exc
        raise JudgeError(f"judge returned an invalid thesis: {last_error}")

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
            "Preserve the strongest disagreement in dissent. Return one JSON object "
            "and nothing else, matching: "
            '{"statement":"...","drivers":[{"text":"...","claim_ids":["clm_..."],'
            '"kind":"thesis"}],"dissent":[{"text":"...","claim_ids":["clm_..."],'
            '"kind":"counter"}],"what_would_change_mind":["..."],'
            '"evidence_gaps":["..."],"claim_ids":["clm_..."]}'
        )


def build_judge() -> Judge:
    return Judge(build_chat_model("judge"))
