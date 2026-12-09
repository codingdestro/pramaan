from datetime import UTC, datetime, timedelta

from pramaan.security.coordination import (
    CoordinationItem,
    detect_coordination,
    hamming,
    simhash,
)

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)
FRAUD = "auditor found fraud in the accounts and the board has resigned"


def an_item(item_id, source, text, hours):
    return CoordinationItem(
        id=item_id,
        source=source,
        published_at=NOW + timedelta(hours=hours),
        text=text,
    )


def test_simhash_is_deterministic():
    assert simhash(FRAUD) == simhash(FRAUD)
    assert hamming(simhash(FRAUD), simhash(FRAUD)) == 0


def test_three_copies_from_two_sources_cluster():
    items = [
        an_item("a", "x", FRAUD, 0),
        an_item("b", "y", FRAUD, 1),
        an_item("c", "x", FRAUD, 2),
    ]

    clusters = detect_coordination(items)

    assert len(clusters) == 1
    assert clusters[0].item_ids == ("a", "b", "c")
    assert clusters[0].sources == ("x", "y")


def test_single_source_does_not_cluster():
    items = [
        an_item("a", "x", FRAUD, 0),
        an_item("b", "x", FRAUD, 1),
        an_item("c", "x", FRAUD, 2),
    ]

    assert detect_coordination(items) == ()


def test_spread_beyond_the_window_does_not_cluster():
    items = [
        an_item("a", "x", FRAUD, 0),
        an_item("b", "y", FRAUD, 24),
        an_item("c", "x", FRAUD, 48),
    ]

    assert detect_coordination(items) == ()


def test_two_items_do_not_cluster():
    items = [an_item("a", "x", FRAUD, 0), an_item("b", "y", FRAUD, 1)]

    assert detect_coordination(items) == ()


def test_different_texts_do_not_cluster():
    items = [
        an_item("a", "x", FRAUD, 0),
        an_item(
            "b",
            "y",
            "company launches a new product in Pune and opens forty two stores",
            1,
        ),
        an_item(
            "c",
            "x",
            "quarterly revenue rose while operating margin expanded steadily",
            2,
        ),
    ]

    assert detect_coordination(items) == ()
