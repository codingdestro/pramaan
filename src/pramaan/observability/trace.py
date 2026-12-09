"""Run traces and node timing."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from time import perf_counter

from pramaan.db.repo import append_event, list_events
from pramaan.domain.models import TraceEvent


class RunTrace:
    def __init__(self, conn: sqlite3.Connection, run_id: str) -> None:
        self._conn = conn
        self._run_id = run_id
        self._seq = len(list_events(conn, run_id))

    def record(
        self,
        stage: str,
        *,
        payload: dict[str, object] | None = None,
        duration_ms: int = 0,
        cost_usd: float = 0.0,
    ) -> TraceEvent:
        event = TraceEvent(
            seq=self._seq,
            stage=stage,
            payload=payload or {},
            at=datetime.now(UTC),
            duration_ms=duration_ms,
            cost_usd=cost_usd,
        )
        append_event(self._conn, self._run_id, event)
        self._seq += 1
        return event


@dataclass
class Span:
    started: float

    def elapsed_ms(self) -> int:
        return int((perf_counter() - self.started) * 1000)


@contextmanager
def measure() -> Iterator[Span]:
    yield Span(started=perf_counter())
