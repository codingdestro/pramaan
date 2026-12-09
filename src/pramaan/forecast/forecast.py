"""Probability forecasts with a resolution rule and base rate."""

import json
from datetime import date, datetime, timedelta

from pramaan.agents.base import ChatInvoker
from pramaan.config import Settings
from pramaan.domain.models import EvidenceBundle, Forecast, Refusal, Thesis
from pramaan.llm.client import build_chat_model
from pramaan.llm.registry import MODELS
from pramaan.observability.metered import MeteredChatModel
from pramaan.observability.usage import UsageLedger
from pramaan.util.json import parse_json_object

DISCLOSURE = "Paper trading only. Research and education, not investment advice."


class Forecaster:
    def __init__(self, model: ChatInvoker) -> None:
        self._model = model

    def forecast(
        self,
        bundle: EvidenceBundle,
        thesis: Thesis,
        *,
        base_rate: float,
        base_rate_n: int,
        as_of: datetime,
        horizon_days: int = 28,
        retries: int = 1,
    ) -> Forecast | Refusal:
        horizon_end = as_of.date() + timedelta(days=horizon_days)
        question = (
            f"Will {bundle.symbol} total return exceed NIFTY 50 total return over "
            f"the {horizon_days} days from {as_of.date().isoformat()} to "
            f"{horizon_end.isoformat()}?"
        )
        resolution = (
            "NSE adjusted close on both dates, total return including dividends. "
            "Equal returns resolve NO."
        )
        prompt = self._prompt(bundle, thesis, question, resolution, base_rate, base_rate_n)
        for _ in range(retries + 1):
            response = self._model.invoke(prompt)
            forecast = self._parse(
                bundle,
                str(response.content),
                question=question,
                resolution=resolution,
                horizon_end=horizon_end,
                base_rate=base_rate,
                base_rate_n=base_rate_n,
                as_of=as_of,
            )
            if forecast is not None:
                return forecast
        return Refusal(
            symbol=bundle.symbol,
            reason="insufficient evidence for a testable probability",
            missing=("a probability with cited evidence",),
            admissions=(),
            disclosures=(DISCLOSURE,),
        )

    def _parse(
        self,
        bundle: EvidenceBundle,
        text: str,
        *,
        question: str,
        resolution: str,
        horizon_end: date,
        base_rate: float,
        base_rate_n: int,
        as_of: datetime,
    ) -> Forecast | None:
        payload = parse_json_object(text)
        raw_probability = payload.get("probability")
        if isinstance(raw_probability, (int, float)):
            probability = float(raw_probability)
        elif isinstance(raw_probability, str):
            try:
                probability = float(raw_probability)
            except ValueError:
                return None
        else:
            return None
        raw_evidence = payload.get("evidence")
        if not isinstance(raw_evidence, list) or not raw_evidence:
            return None
        evidence = tuple(str(item) for item in raw_evidence)
        claim_ids = {claim.id for claim in bundle.claims}
        if not set(evidence) <= claim_ids:
            return None
        return Forecast(
            question=question,
            resolution_rule=resolution,
            horizon_end=horizon_end,
            probability=min(0.95, max(0.05, probability)),
            base_rate=min(1.0, max(0.0, base_rate)),
            base_rate_n=max(0, base_rate_n),
            evidence=evidence,
            as_of=as_of,
        )

    def _prompt(
        self,
        bundle: EvidenceBundle,
        thesis: Thesis,
        question: str,
        resolution: str,
        base_rate: float,
        base_rate_n: int,
    ) -> str:
        evidence = json.dumps(bundle.model_dump(mode="json"), separators=(",", ":"))
        thesis_json = json.dumps(thesis.model_dump(mode="json"), separators=(",", ":"))
        return (
            f"You are the forecaster for {bundle.symbol}. "
            f"Question: {question} Resolution: {resolution} "
            f"Base rate: {base_rate:.3f} over n={base_rate_n}. "
            f"Evidence bundle: {evidence}\nThesis: {thesis_json}\n"
            "Return one JSON object and nothing else, matching: "
            '{"probability":0.62,"evidence":["clm_..."],"rationale":"..."}'
        )


def build_forecaster(ledger: UsageLedger | None = None) -> Forecaster:
    if ledger is None:
        return Forecaster(build_chat_model("forecaster"))
    settings = Settings()
    return Forecaster(
        MeteredChatModel(
            build_chat_model("forecaster", settings),
            stage="forecaster",
            model_name=(
                settings.cheap_model if settings.cheap_mode else MODELS["forecaster"].model
            ),
            ledger=ledger,
        )
    )
