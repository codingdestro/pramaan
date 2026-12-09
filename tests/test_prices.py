from datetime import UTC, datetime

import pytest

from pramaan.llm.prices import DEFAULT_PRICES, ModelPrice, PriceBook
from pramaan.llm.registry import MODELS


def test_cached_prices_cover_every_configured_model():
    book = PriceBook.load()
    for model in {spec.model for spec in MODELS.values()}:
        assert book.price(model) is not None, model


def test_cost_uses_off_peak_rates_at_night():
    price = ModelPrice(
        name="Cheap",
        input_per_mtok=0.15,
        output_per_mtok=0.60,
        cache_read_per_mtok=0.003,
        peak_input_per_mtok=0.30,
        peak_output_per_mtok=1.20,
    )

    cost = price.cost(
        input_tokens=1000,
        output_tokens=500,
        at=datetime(2026, 12, 9, 20, 0, tzinfo=UTC),
    )

    assert cost == pytest.approx(0.00045)


def test_cost_uses_peak_rates_on_weekday_mornings():
    price = ModelPrice(
        name="Cheap",
        input_per_mtok=0.15,
        output_per_mtok=0.60,
        peak_input_per_mtok=0.30,
        peak_output_per_mtok=1.20,
    )

    cost = price.cost(
        input_tokens=1000,
        output_tokens=500,
        at=datetime(2026, 12, 9, 2, 0, tzinfo=UTC),
    )

    assert cost == pytest.approx(0.0009)


def test_weekends_stay_off_peak():
    price = ModelPrice(
        name="Cheap",
        input_per_mtok=0.15,
        output_per_mtok=0.60,
        peak_input_per_mtok=0.30,
        peak_output_per_mtok=1.20,
    )

    cost = price.cost(
        input_tokens=1000,
        output_tokens=0,
        at=datetime(2026, 12, 12, 2, 0, tzinfo=UTC),
    )

    assert cost == pytest.approx(0.00015)


def test_cache_reads_use_the_cache_rate():
    price = ModelPrice(
        name="Cheap",
        input_per_mtok=0.15,
        output_per_mtok=0.60,
        cache_read_per_mtok=0.003,
    )

    cost = price.cost(
        input_tokens=1000,
        output_tokens=0,
        cache_read_tokens=500,
        at=datetime(2026, 12, 9, 20, 0, tzinfo=UTC),
    )

    assert cost == pytest.approx(0.0000765)


def test_cached_json_is_the_official_source():
    book = PriceBook.load(DEFAULT_PRICES)

    assert book.source == "https://commandcode.ai/models"
    assert book.fetched_at.tzinfo is not None
