"""Forecast calibration metrics."""

from collections.abc import Sequence
from math import log

from pydantic import Field

from pramaan.domain.models import Contract


class ForecastRecord(Contract):
    probability: float = Field(gt=0, lt=1)
    outcome: bool


class ReliabilityBucket(Contract):
    lower: float = Field(ge=0, le=1)
    upper: float = Field(ge=0, le=1)
    n: int = Field(ge=0)
    observed: float = Field(ge=0, le=1)


class CalibrationReport(Contract):
    brier: float = Field(ge=0, le=1)
    log_loss: float = Field(ge=0)
    n: int = Field(ge=0)
    reliability: tuple[ReliabilityBucket, ...]


def evaluate_forecasts(records: Sequence[ForecastRecord]) -> CalibrationReport:
    if not records:
        return CalibrationReport(brier=0.0, log_loss=0.0, n=0, reliability=())
    brier = sum(
        (record.probability - (1.0 if record.outcome else 0.0)) ** 2 for record in records
    ) / len(records)
    log_loss = -sum(
        log(min(1 - 1e-9, max(1e-9, record.probability)))
        if record.outcome
        else log(min(1 - 1e-9, max(1e-9, 1 - record.probability)))
        for record in records
    ) / len(records)
    buckets: list[ReliabilityBucket] = []
    for lower in (0.0, 0.2, 0.4, 0.6, 0.8):
        upper = lower + 0.2
        members = [record for record in records if lower <= record.probability < upper]
        if not members:
            continue
        observed = sum(1 for record in members if record.outcome) / len(members)
        buckets.append(
            ReliabilityBucket(lower=lower, upper=upper, n=len(members), observed=observed)
        )
    return CalibrationReport(
        brier=brier,
        log_loss=log_loss,
        n=len(records),
        reliability=tuple(buckets),
    )
