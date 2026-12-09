"""State carried through the research graph."""

from datetime import datetime
from typing import TypedDict

from pramaan.domain.models import Admission, Claim, Forecast, RawItem, TraceEvent


class ResearchState(TypedDict, total=False):
    run_id: str
    symbol: str
    as_of: datetime
    items: tuple[RawItem, ...]
    admissions: tuple[Admission, ...]
    claims: tuple[Claim, ...]
    forecast: Forecast | None
    verdict: str
    cost_usd: float
    trace: tuple[TraceEvent, ...]
