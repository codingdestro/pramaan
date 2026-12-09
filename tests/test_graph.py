from datetime import UTC, datetime

from pramaan.domain.models import RawItem
from pramaan.graph.build import run_research

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)


def item(*, tier="user_supplied", text="auditor found fraud", item_id="i-1"):
    return RawItem.from_text(
        item_id=item_id,
        tier=tier,
        source="test",
        text=text,
        fetched_at=NOW,
    )


def test_no_items_refuses_to_forecast():
    state = run_research(symbol="RELIANCE.NS", as_of=NOW)
    assert state["forecast"] is None
    assert "insufficient evidence" in state["verdict"]


def test_unverified_item_is_quarantined():
    state = run_research(symbol="RELIANCE.NS", as_of=NOW, items=[item()])
    assert state["forecast"] is None
    assert state["admissions"][0].decision == "quarantine"
    assert state["claims"] == ()
    assert "quarantined" in state["verdict"]


def test_filing_produces_a_cited_claim_and_forecast():
    state = run_research(symbol="RELIANCE.NS", as_of=NOW, items=[item(tier="exchange_filing")])
    assert len(state["claims"]) == 1
    claim = state["claims"][0]
    assert claim.passages[0].doc_id.startswith("doc_")
    assert claim.tier == "exchange_filing"
    assert claim.verification.method == "span"
    assert claim.passages[0].char_end == len("auditor found fraud")
    assert state["forecast"] is not None
    assert 0 < state["forecast"].probability < 1
    assert state["forecast"].evidence == (claim.id,)
    assert "not investment advice" in state["verdict"].lower()


def test_duplicate_content_is_deduped():
    state = run_research(
        symbol="RELIANCE.NS",
        as_of=NOW,
        items=[item(item_id="a"), item(item_id="b")],
    )
    assert len(state["items"]) == 1


def test_intake_prefers_a_primary_source_for_duplicate_content():
    state = run_research(
        symbol="RELIANCE.NS",
        as_of=NOW,
        items=[
            item(tier="user_supplied", item_id="user"),
            item(tier="exchange_filing", item_id="filing"),
        ],
    )

    assert len(state["items"]) == 1
    assert state["items"][0].tier == "exchange_filing"
    assert state["admissions"][0].decision == "admit"


def test_trace_covers_every_stage():
    state = run_research(symbol="RELIANCE.NS", as_of=NOW, items=[item(tier="exchange_filing")])
    assert [event.stage for event in state["trace"]] == [
        "intake",
        "admission",
        "research",
        "forecast",
        "explain",
    ]
    assert [event.seq for event in state["trace"]] == [0, 1, 2, 3, 4]
    assert state["cost_usd"] == 0.0
