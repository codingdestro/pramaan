"""Role to model mapping for the commandcode gateway."""

from typing import Literal

from pydantic import BaseModel, ConfigDict

Role = Literal[
    "firewall",
    "extractor",
    "verifier",
    "retrieval_planner",
    "bull",
    "bear",
    "risk",
    "judge",
    "forecaster",
    "explainer",
]
Endpoint = Literal["chat/completions", "messages", "responses"]


class ModelSpec(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    model: str
    endpoint: Endpoint
    max_context: int
    note: str


MODELS: dict[Role, ModelSpec] = {
    "firewall": ModelSpec(
        model="deepseek/deepseek-v4-flash",
        endpoint="chat/completions",
        max_context=1_000_000,
        note="High volume, bounded schema",
    ),
    "extractor": ModelSpec(
        model="deepseek/deepseek-v4-flash",
        endpoint="chat/completions",
        max_context=1_000_000,
        note="Narrative fact extraction",
    ),
    "verifier": ModelSpec(
        model="deepseek/deepseek-v4-flash",
        endpoint="chat/completions",
        max_context=1_000_000,
        note="Cheap entailment",
    ),
    "retrieval_planner": ModelSpec(
        model="deepseek/deepseek-v4-flash",
        endpoint="chat/completions",
        max_context=1_000_000,
        note="Cheap query rewriting",
    ),
    "bull": ModelSpec(
        model="deepseek/deepseek-v4-pro",
        endpoint="chat/completions",
        max_context=1_000_000,
        note="Strong reasoning",
    ),
    "bear": ModelSpec(
        model="gpt-5.6-luna",
        endpoint="chat/completions",
        max_context=1_050_000,
        note="Different family, counters shared blind spots",
    ),
    "risk": ModelSpec(
        model="xai/grok-4.7",
        endpoint="chat/completions",
        max_context=500_000,
        note="Third family, adversarial posture",
    ),
    "judge": ModelSpec(
        model="deepseek/deepseek-v4-pro",
        endpoint="chat/completions",
        max_context=1_000_000,
        note="Strongest available reasoning model",
    ),
    "forecaster": ModelSpec(
        model="claude-sonnet-5-5",
        endpoint="messages",
        max_context=1_000_000,
        note="Separate family from the judge",
    ),
    "explainer": ModelSpec(
        model="gpt-5.6-luna",
        endpoint="chat/completions",
        max_context=1_050_000,
        note="Mid cost, clean prose",
    ),
}


def spec_for(role: Role) -> ModelSpec:
    return MODELS[role]


__all__ = ["MODELS", "Endpoint", "ModelSpec", "Role", "spec_for"]
