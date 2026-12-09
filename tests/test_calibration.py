import pytest

from pramaan.eval.forecasts import ForecastRecord, evaluate_forecasts


def test_brier_and_log_loss_are_hand_computable():
    records = (
        ForecastRecord(probability=0.8, outcome=True),
        ForecastRecord(probability=0.2, outcome=False),
    )

    report = evaluate_forecasts(records)

    assert report.brier == pytest.approx(0.04)
    assert report.log_loss == pytest.approx(0.2231435513, abs=1e-6)
    assert report.n == 2


def test_reliability_buckets_report_counts_and_observed_rates():
    records = (
        ForecastRecord(probability=0.85, outcome=True),
        ForecastRecord(probability=0.82, outcome=False),
        ForecastRecord(probability=0.15, outcome=False),
    )

    report = evaluate_forecasts(records)

    buckets = {bucket.lower: bucket for bucket in report.reliability}
    assert buckets[0.8].n == 2
    assert buckets[0.8].observed == pytest.approx(0.5)
    assert buckets[0.0].n == 1
    assert buckets[0.0].observed == pytest.approx(0.0)


def test_empty_records_return_an_empty_report():
    report = evaluate_forecasts(())

    assert report.n == 0
    assert report.brier == 0.0
    assert report.reliability == ()
