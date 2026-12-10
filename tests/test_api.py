from datetime import UTC, date, datetime

from fastapi.testclient import TestClient

from pramaan.api.app import create_app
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
from pramaan.domain.models import Admission, TraceEvent

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)
RUN_ID = "run_0123456789abcdef"
CHILD_ID = "run_1111111111111111"
DONE_ID = "run_2222222222222222"
REFUSED_ID = "run_3333333333333333"
QUARANTINE_ID = "run_4444444444444444"
CLAIM_ID = "clm_0123456789abcdef"
DOC_ID = "doc_0123456789abcdef"
DISCLOSURE = "Paper trading only. Research and education, not investment advice."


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
