import json
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from langchain_core.language_models.fake_chat_models import FakeListChatModel

from pramaan.agents.bundle import build_bundle
from pramaan.agents.judge import Judge, JudgeError
from pramaan.domain.ids import claim_id, passage_id
from pramaan.domain.models import AgentView, Claim, Passage, Verification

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


def a_view(role, claim_id_value, stance):
    return AgentView(
        role=role,
        stance=stance,
        arguments=(
            {
                "text": "Revenue evidence",
                "claim_ids": (claim_id_value,),
                "kind": "thesis",
            },
        ),
        assumptions=(),
        open_questions=(),
        confidence=0.6,
    )


def a_thesis(claim_id_value, dissent=True):
    return json.dumps(
        {
            "statement": "Revenue supports a positive view.",
            "drivers": [
                {
                    "text": "Revenue grew",
                    "claim_ids": [claim_id_value],
                    "kind": "thesis",
                }
            ],
            "dissent": (
                [
                    {
                        "text": "Growth is contested",
                        "claim_ids": [claim_id_value],
                        "kind": "counter",
                    }
                ]
                if dissent
                else []
            ),
            "what_would_change_mind": ["A filing showing lower revenue"],
            "evidence_gaps": ["No cash flow"],
            "claim_ids": [claim_id_value],
        }
    )


def test_judge_returns_a_thesis():
    bundle = a_bundle()
    cid = bundle.claims[0].id
    views = (
        a_view("bull", cid, "positive"),
        a_view("bear", cid, "negative"),
        a_view("risk", cid, "cautious"),
    )

    thesis = Judge(FakeListChatModel(responses=[a_thesis(cid)])).run(bundle, views)

    assert thesis.claim_ids == (cid,)
    assert thesis.dissent


def test_judge_falls_back_on_an_empty_response():
    bundle = a_bundle()
    cid = bundle.claims[0].id
    views = (a_view("bull", cid, "positive"),)

    thesis = Judge(FakeListChatModel(responses=["{}"])).run(bundle, views)

    assert thesis.drivers
    assert thesis.claim_ids == (cid,)
    assert "Template fallback" in thesis.evidence_gaps[0]


def test_judge_requires_dissent_when_views_disagree():
    bundle = a_bundle()
    cid = bundle.claims[0].id
    views = (
        a_view("bull", cid, "positive"),
        a_view("bear", cid, "negative"),
        a_view("risk", cid, "cautious"),
    )
    model = FakeListChatModel(
        responses=[a_thesis(cid, dissent=False), a_thesis(cid, dissent=False)]
    )

    with pytest.raises(JudgeError):
        Judge(model).run(bundle, views)


def test_judge_rejects_an_unknown_claim():
    bundle = a_bundle()
    cid = bundle.claims[0].id
    views = (a_view("bull", cid, "positive"),)
    unknown = a_thesis("clm_ffffffffffffffff")

    with pytest.raises(JudgeError):
        Judge(FakeListChatModel(responses=[unknown, unknown])).run(bundle, views)


def test_judge_retries_invalid_json():
    bundle = a_bundle()
    cid = bundle.claims[0].id
    views = (
        a_view("bull", cid, "positive"),
        a_view("bear", cid, "negative"),
    )

    thesis = Judge(FakeListChatModel(responses=["not json", a_thesis(cid)])).run(bundle, views)

    assert thesis.statement
