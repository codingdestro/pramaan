from datetime import UTC, datetime

from langchain_core.messages import AIMessage

from pramaan.llm.prices import PriceBook
from pramaan.observability.metered import MeteredChatModel
from pramaan.observability.usage import UsageLedger

AT = datetime(2026, 12, 9, 20, 0, tzinfo=UTC)


class FakeUsageModel:
    def invoke(self, input: str) -> AIMessage:
        return AIMessage(
            content="OK",
            usage_metadata={
                "input_tokens": 1000,
                "output_tokens": 500,
                "total_tokens": 1500,
                "input_token_details": {"cache_read": 200},
            },
        )


def test_ledger_totals_and_stages():
    ledger = UsageLedger(PriceBook.load())
    ledger.record(
        stage="bull",
        model="deepseek/deepseek-v4-flash",
        input_tokens=1000,
        output_tokens=500,
        at=AT,
    )
    ledger.record(
        stage="judge",
        model="deepseek/deepseek-v4-pro",
        input_tokens=200,
        output_tokens=100,
        at=AT,
    )

    totals = ledger.totals()
    assert totals.calls == 2
    assert totals.input_tokens == 1200
    assert totals.output_tokens == 600
    assert totals.cost_usd > 0
    assert ledger.for_stage("bull").calls == 1
    assert ledger.for_stages(("bull", "judge")).calls == 2


def test_unpriced_model_keeps_tokens_and_marks_cost_unknown():
    ledger = UsageLedger(PriceBook.empty())

    record = ledger.record(
        stage="judge",
        model="unknown/model",
        input_tokens=10,
        output_tokens=5,
        at=AT,
    )

    assert record.input_tokens == 10
    assert record.cost_usd == 0
    assert record.priced is False
    assert ledger.totals().priced is False


def test_metered_model_records_usage():
    ledger = UsageLedger(PriceBook.load())
    model = MeteredChatModel(
        FakeUsageModel(),  # type: ignore[arg-type]
        stage="judge",
        model_name="deepseek/deepseek-v4-flash",
        ledger=ledger,
    )

    response = model.invoke("hello")

    assert response.content == "OK"
    record = ledger.records()[0]
    assert record.input_tokens == 1000
    assert record.output_tokens == 500
    assert record.cache_read_tokens == 200
    assert record.cost_usd > 0
