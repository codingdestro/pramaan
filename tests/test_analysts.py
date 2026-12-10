import json
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from langchain_core.language_models.fake_chat_models import FakeListChatModel

from pramaan.agents.analysts import AnalystError, AnalystPanel
from pramaan.agents.bundle import build_bundle
from pramaan.domain.ids import claim_id, passage_id
from pramaan.domain.models import Claim, Passage, Verification

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)
DOC = "doc_0123456789abcdef"
RUN = "run_0123456789abcdef"
SYMBOL = "DEMO.NS"


def a_bundle():
    text = "Revenue grew 12 percent"
    passage = Passage(
        id=passage_id(DOC, 0, len(text)),
        doc_id=DOC,
        char_start=0,
        char_end=len(text),
        text=text,
    )
    claim = Claim(
        id=claim_id(RUN, DOC, 0, "revenue"),
        subject=SYMBOL,
        predicate="revenue",
        value=Decimal("1200"),
        as_of=date(2026, 11, 20),
        tier="exchange_filing",
        passages=(passage,),
        status="supported",
        verification=Verification(method="numeric", score=1.0, checked_at=NOW),
    )
    return build_bundle((claim,), (), symbol=SYMBOL, as_of=NOW)


def a_view(role, claim_ids, stance="positive", arguments=None):
    return json.dumps(
        {
            "role": role,
            "stance": stance,
            "arguments": arguments
            if arguments is not None
            else [
                {
                    "text": "Revenue grew",
                    "claim_ids": claim_ids,
                    "kind": "thesis",
                }
            ],
            "assumptions": [],
            "open_questions": [],
            "confidence": 0.7,
        }
    )


def panel(responses):
    return AnalystPanel(
        {role: FakeListChatModel(responses=responses[role]) for role in ("bull", "bear", "risk")}
    )


def test_panel_returns_three_views():
    bundle = a_bundle()
    claim_ids = [bundle.claims[0].id]

    views = panel(
        {
            "bull": [a_view("bull", claim_ids, "positive")],
            "bear": [a_view("bear", claim_ids, "negative")],
            "risk": [a_view("risk", claim_ids, "cautious")],
        }
    ).run(bundle)

    assert [view.role for view in views] == ["bull", "bear", "risk"]
    assert all(view.arguments for view in views)


def test_panel_retries_an_uncited_view():
    bundle = a_bundle()
    claim_ids = [bundle.claims[0].id]
    uncited = a_view("bull", [], "positive")

    views = panel(
        {
            "bull": [uncited, a_view("bull", claim_ids, "positive")],
            "bear": [a_view("bear", claim_ids, "negative")],
            "risk": [a_view("risk", claim_ids, "cautious")],
        }
    ).run(bundle)

    assert len(views) == 3


def test_panel_falls_back_after_empty_responses():
    bundle = a_bundle()
    claim_ids = [bundle.claims[0].id]

    views = panel(
        {
            "bull": ["{}", "{}"],
            "bear": [a_view("bear", claim_ids, "negative")],
            "risk": [a_view("risk", claim_ids, "cautious")],
        }
    ).run(bundle)

    assert len(views) == 3
    assert views[0].role == "bull"
    assert views[0].arguments
    assert views[0].confidence == 0.5


def test_panel_rejects_an_unknown_claim():
    bundle = a_bundle()
    unknown = a_view("bull", ["clm_ffffffffffffffff"], "positive")

    with pytest.raises(AnalystError):
        panel(
            {
                "bull": [unknown, unknown],
                "bear": [a_view("bear", [bundle.claims[0].id], "negative")],
                "risk": [a_view("risk", [bundle.claims[0].id], "cautious")],
            }
        ).run(bundle)


def test_panel_rejects_a_wrong_role():
    bundle = a_bundle()
    wrong = a_view("bear", [bundle.claims[0].id], "positive")

    with pytest.raises(AnalystError):
        panel(
            {
                "bull": [wrong, wrong],
                "bear": [a_view("bear", [bundle.claims[0].id], "negative")],
                "risk": [a_view("risk", [bundle.claims[0].id], "cautious")],
            }
        ).run(bundle)


def test_panel_rejects_an_empty_argument_list():
    bundle = a_bundle()
    empty = a_view("bull", [bundle.claims[0].id], arguments=[])

    with pytest.raises(AnalystError):
        panel(
            {
                "bull": [empty, empty],
                "bear": [a_view("bear", [bundle.claims[0].id], "negative")],
                "risk": [a_view("risk", [bundle.claims[0].id], "cautious")],
            }
        ).run(bundle)
