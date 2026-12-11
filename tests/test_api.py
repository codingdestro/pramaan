from datetime import UTC, date, datetime

from fastapi.testclient import TestClient

from pramaan.api.app import create_app
from pramaan.api.pipeline import _Trace
from pramaan.api.schemas import (
    ClaimView,
    DiffView,
    FeedRequest,
    HealthView,
    ModelStatus,
    PassageView,
    RunRequest,
    RunStatus,
    SectionView,
    SentenceView,
    VerdictView,
)
from pramaan.data.providers.base import ProviderHealth
from pramaan.domain.models import Admission, AgentView, Argument, Thesis, TraceEvent

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)
RUN_ID = "run_0123456789abcdef"
CHILD_ID = "run_1111111111111111"
DONE_ID = "run_2222222222222222"
REFUSED_ID = "run_3333333333333333"
QUARANTINE_ID = "run_4444444444444444"
RICH_ID = "run_5555555555555555"
CLAIM_ID = "clm_0123456789abcdef"
DOC_ID = "doc_0123456789abcdef"
DISCLOSURE = "Paper trading only. Research and education, not investment advice."
QUESTION = "Will DEMO.NS beat NIFTY 50 by 2027-01-06?"
RESOLUTION_RULE = "Resolve yes when the close beats NIFTY 50 on the horizon date."


def a_verdict() -> VerdictView:
    return VerdictView(
        symbol="DEMO.NS",
        probability=0.62,
        base_rate=0.5,
        base_rate_n=10,
        horizon_end=date(2027, 1, 6),
        sections=(
            SectionView(
                title="Outlook",
                sentences=(
                    SentenceView(
                        text="62.0% chance that DEMO.NS beats NIFTY 50.",
                        kind="claim",
                        claim_ids=(CLAIM_ID,),
                    ),
                ),
            ),
        ),
        disclosures=(DISCLOSURE,),
        grade=9.0,
        policy_passed=True,
        run_id=DONE_ID,
        as_of=NOW,
        tier="exchange_filing",
        cost_usd=0.001,
    )


def a_thesis() -> Thesis:
    return Thesis(
        statement="DEMO.NS holds its margin into the quarter.",
        drivers=(Argument(text="Revenue grew 12%.", claim_ids=(CLAIM_ID,), kind="thesis"),),
        dissent=(Argument(text="Costs rose faster.", claim_ids=(CLAIM_ID,), kind="counter"),),
        what_would_change_mind=("A margin cut in the next filing.",),
        evidence_gaps=("No segment breakdown.",),
        claim_ids=(CLAIM_ID,),
    )


def a_panel() -> tuple[AgentView, ...]:
    return (
        AgentView(
            role="bull",
            stance="positive",
            arguments=(Argument(text="Revenue grew 12%.", claim_ids=(CLAIM_ID,), kind="thesis"),),
            assumptions=("Margins hold.",),
            open_questions=("What does the next filing say?",),
            confidence=0.6,
        ),
        AgentView(
            role="bear",
            stance="negative",
            arguments=(Argument(text="Costs rose faster.", claim_ids=(CLAIM_ID,), kind="counter"),),
            assumptions=(),
            open_questions=(),
            confidence=0.4,
        ),
    )


def a_rich_verdict() -> VerdictView:
    return a_verdict().model_copy(
        update={
            "question": QUESTION,
            "resolution_rule": RESOLUTION_RULE,
            "thesis": a_thesis(),
            "panel": a_panel(),
        }
    )


class FakeService:
    def __init__(self) -> None:
        self.last_request: RunRequest | None = None
        self._runs = {
            RUN_ID: RunStatus(id=RUN_ID, symbol="DEMO.NS", as_of=NOW, status="queued"),
            CHILD_ID: RunStatus(
                id=CHILD_ID,
                symbol="DEMO.NS",
                as_of=NOW,
                status="queued",
                parent_run_id=RUN_ID,
            ),
            DONE_ID: RunStatus(
                id=DONE_ID,
                symbol="DEMO.NS",
                as_of=NOW,
                status="done",
                verdict=a_verdict(),
                trace=(
                    TraceEvent(
                        seq=0,
                        stage="ingest",
                        at=NOW,
                        duration_ms=1,
                        cost_usd=0.001,
                        input_tokens=10,
                        output_tokens=5,
                    ),
                ),
                cost_usd=0.001,
                admissions=(
                    Admission(
                        item_id=DOC_ID,
                        tier="exchange_filing",
                        decision="admit",
                        controls=("primary_source",),
                        reasons=("exchange_filing admitted",),
                    ),
                ),
            ),
            QUARANTINE_ID: RunStatus(
                id=QUARANTINE_ID,
                symbol="DEMO.NS",
                as_of=NOW,
                status="done",
                quarantined=(DOC_ID,),
                suspicious=("ignore previous instructions",),
            ),
            RICH_ID: RunStatus(
                id=RICH_ID,
                symbol="DEMO.NS",
                as_of=NOW,
                status="done",
                verdict=a_rich_verdict(),
                cost_usd=0.001,
            ),
        }

    def start(self, request: RunRequest) -> RunStatus:
        self.last_request = request
        return self._runs[RUN_ID].model_copy(
            update={
                "symbol": request.symbol,
                "provider_mode": request.provider_mode,
                "sources": ("filings",),
                "url": request.url,
            }
        )

    def get(self, run_id: str) -> RunStatus | None:
        return self._runs.get(run_id)

    def runs(self) -> tuple[RunStatus, ...]:
        return tuple(self._runs.values())

    def feed(self, run_id: str, request: FeedRequest) -> RunStatus | None:
        if run_id not in self._runs:
            return None
        return self._runs[CHILD_ID]

    def diff(self, run_id: str) -> DiffView | None:
        if run_id != CHILD_ID:
            return None
        return DiffView(
            parent_run_id=RUN_ID,
            child_run_id=CHILD_ID,
            added_claims=(CLAIM_ID,),
            removed_claims=(),
            probability_before=0.5,
            probability_after=0.62,
        )

    def latest_verdict(self, symbol: str) -> VerdictView | None:
        return a_verdict() if symbol == "DEMO.NS" else None

    def claim(self, claim_id: str) -> ClaimView | None:
        if claim_id != CLAIM_ID:
            return None
        return ClaimView(
            id=CLAIM_ID,
            subject="DEMO.NS",
            predicate="revenue",
            value="1200",
            unit="crore",
            as_of=date(2026, 9, 30),
            tier="exchange_filing",
            status="supported",
            passages=(
                PassageView(
                    doc_id=DOC_ID,
                    char_start=0,
                    char_end=5,
                    text="Revenue",
                ),
            ),
            before="Reported ",
            after=" grew 12%.",
            title="Demo filing",
            source="snapshot",
            content_hash="a" * 64,
            fetched_at=NOW,
        )

    def health(self) -> HealthView:
        return HealthView(
            ok=True,
            providers=(
                ProviderHealth(
                    name="snapshot",
                    ok=True,
                    latency_ms=1,
                    checked_at=NOW,
                ),
            ),
            models=(
                ModelStatus(
                    role="judge",
                    model="deepseek/deepseek-v4-flash",
                    endpoint="chat/completions",
                    cheap_mode=True,
                ),
            ),
        )

    def replay(self, run_id: str) -> RunStatus | None:
        return self._runs.get(run_id)


def client() -> TestClient:
    return TestClient(create_app(FakeService()))


def test_start_run_returns_queued_status():
    response = client().post("/runs", json={"symbol": "DEMO.NS"})

    assert response.status_code == 202
    body = response.json()
    assert body["id"] == RUN_ID
    assert body["status"] == "queued"


def test_start_run_rejects_an_invalid_symbol():
    response = client().post("/runs", json={"symbol": "NOT_A_SYMBOL"})

    assert response.status_code == 422


def test_get_run_returns_the_verdict():
    response = client().get(f"/runs/{DONE_ID}")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "done"
    assert body["verdict"]["probability"] == 0.62
    assert body["verdict"]["policy_passed"] is True


def test_get_missing_run_returns_404():
    response = client().get("/runs/run_ffffffffffffffff")

    assert response.status_code == 404


def test_feed_starts_a_child_run():
    response = client().post(
        f"/runs/{RUN_ID}/feed",
        json={"item": "Revenue grew.", "tier": "user_supplied"},
    )

    assert response.status_code == 202
    assert response.json()["parent_run_id"] == RUN_ID


def test_diff_returns_added_claims():
    response = client().get(f"/runs/{CHILD_ID}/diff")

    assert response.status_code == 200
    body = response.json()
    assert body["added_claims"] == [CLAIM_ID]
    assert body["probability_after"] == 0.62


def test_latest_verdict_by_symbol():
    response = client().get("/symbols/DEMO.NS/verdict")

    assert response.status_code == 200
    assert response.json()["symbol"] == "DEMO.NS"


def test_latest_verdict_rejects_a_bad_symbol():
    response = client().get("/symbols/BAD/verdict")

    assert response.status_code == 422


def test_claim_returns_the_passage():
    response = client().get(f"/claims/{CLAIM_ID}")

    assert response.status_code == 200
    body = response.json()
    assert body["passages"][0]["text"] == "Revenue"
    assert body["content_hash"] == "a" * 64


def test_missing_claim_returns_404():
    response = client().get("/claims/clm_ffffffffffffffff")

    assert response.status_code == 404


def test_health_reports_providers_and_models():
    response = client().get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    assert body["models"][0]["cheap_mode"] is True


def test_replay_returns_the_stored_run():
    response = client().post(f"/runs/{DONE_ID}/replay")

    assert response.status_code == 200
    assert response.json()["id"] == DONE_ID


def test_verdict_view_round_trips_the_analysis_detail():
    view = a_rich_verdict()

    restored = VerdictView.model_validate_json(view.model_dump_json())

    assert restored.question == QUESTION
    assert restored.resolution_rule == RESOLUTION_RULE
    assert restored.thesis is not None
    assert restored.thesis.statement == "DEMO.NS holds its margin into the quarter."
    assert [analyst.role for analyst in restored.panel] == ["bull", "bear"]
    assert restored.model_dump_json() == view.model_dump_json()


def test_verdict_view_defaults_the_analysis_detail():
    view = a_verdict()

    body = view.model_dump(mode="json")
    restored = VerdictView.model_validate_json(view.model_dump_json())

    assert body["question"] is None
    assert body["resolution_rule"] is None
    assert body["thesis"] is None
    assert body["panel"] == []
    assert restored.question is None
    assert restored.resolution_rule is None
    assert restored.thesis is None
    assert restored.panel == ()
    assert restored.probability == 0.62


def test_get_run_includes_the_analysis_detail():
    response = client().get(f"/runs/{RICH_ID}")

    assert response.status_code == 200
    body = response.json()
    assert body["verdict"]["question"] == QUESTION
    assert body["verdict"]["resolution_rule"] == RESOLUTION_RULE
    assert body["verdict"]["thesis"]["statement"] == "DEMO.NS holds its margin into the quarter."
    assert [analyst["role"] for analyst in body["verdict"]["panel"]] == ["bull", "bear"]
    assert body["verdict"]["panel"][0]["arguments"][0]["claim_ids"] == [CLAIM_ID]
    assert body["verdict"]["panel"][0]["confidence"] == 0.6


def test_trace_publishes_each_event_as_it_completes():
    published: list[tuple[TraceEvent, ...]] = []
    trace = _Trace(published.append)

    trace.add("ingest")
    trace.add("admit")

    assert [[event.stage for event in events] for events in published] == [
        ["ingest"],
        ["ingest", "admit"],
    ]
