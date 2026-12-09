from datetime import UTC, datetime

import pytest

from pramaan.db.repo import connect, create_run, init_db, list_events
from pramaan.domain.ids import new_run_id
from pramaan.domain.models import RunContext
from pramaan.observability.cost import (
    BudgetExceeded,
    CostMeter,
    Price,
    UnknownModelError,
)
from pramaan.observability.trace import RunTrace, measure

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)
SYMBOL = "RELIANCE.NS"


@pytest.fixture()
def conn(tmp_path):
    connection = connect(tmp_path / "pramaan.db")
    init_db(connection)
    return connection


@pytest.fixture()
def run(conn):
    context = RunContext(id=new_run_id(), symbol=SYMBOL, as_of=NOW, mode="live")
    create_run(conn, context)
    return context


def test_run_trace_assigns_sequential_events(conn, run):
    trace = RunTrace(conn, run.id)
    first = trace.record("intake")
    second = trace.record("admission", payload={"n": 1}, duration_ms=5, cost_usd=0.01)

    events = list_events(conn, run.id)
    assert [event.seq for event in events] == [0, 1]
    assert [event.stage for event in events] == ["intake", "admission"]
    assert first.duration_ms == 0
    assert second.payload == {"n": 1}


def test_run_trace_resumes_after_reopen(conn, run):
    RunTrace(conn, run.id).record("intake")
    RunTrace(conn, run.id).record("admission")

    assert [event.seq for event in list_events(conn, run.id)] == [0, 1]


def test_cost_meter_uses_injected_prices():
    meter = CostMeter({"model-a": Price(input_per_mtok=1.0, output_per_mtok=2.0)})

    cost = meter.record("model-a", input_tokens=1000, output_tokens=500)

    assert cost == pytest.approx(0.002)
    assert meter.total_usd == pytest.approx(0.002)


def test_cost_meter_rejects_an_unpriced_model():
    meter = CostMeter({})

    with pytest.raises(UnknownModelError):
        meter.record("model-a", input_tokens=1, output_tokens=1)


def test_budget_is_enforced():
    meter = CostMeter(
        {"model-a": Price(input_per_mtok=1.0, output_per_mtok=1.0)},
        budget_usd=0.001,
    )

    with pytest.raises(BudgetExceeded):
        meter.record("model-a", input_tokens=2000, output_tokens=0)

    assert meter.total_usd > 0.001


def test_measure_reports_elapsed_ms(monkeypatch):
    ticks = iter([10.0, 10.25])
    monkeypatch.setattr("pramaan.observability.trace.perf_counter", lambda: next(ticks))

    with measure() as span:
        pass

    assert span.elapsed_ms() == 250
