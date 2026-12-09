from datetime import UTC, datetime

from test_api import DONE_ID, a_verdict

from pramaan.api.pipeline import ResearchService
from pramaan.api.schemas import RunStatus
from pramaan.replay import ReplayStore

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)


def a_status() -> RunStatus:
    return RunStatus(
        id=DONE_ID,
        symbol="DEMO.NS",
        as_of=NOW,
        status="done",
        verdict=a_verdict(),
    )


def test_store_round_trips_a_run(tmp_path):
    store = ReplayStore(tmp_path / "replays")
    store.save(a_status())

    loaded = store.load(DONE_ID)

    assert loaded is not None
    assert loaded.verdict is not None
    assert loaded.verdict.probability == 0.62
    assert store.latest("DEMO.NS") is not None


def test_store_rejects_path_traversal(tmp_path):
    store = ReplayStore(tmp_path / "replays")

    assert store.load("../../etc/passwd") is None


def test_service_loads_a_stored_run_without_a_provider(tmp_path):
    root = tmp_path / "replays"
    ReplayStore(root).save(a_status())
    service = ResearchService(
        db_path=str(tmp_path / "test.db"),
        snapshot=str(tmp_path / "missing.jsonl"),
        replay_root=str(root),
    )

    loaded = service.get(DONE_ID)
    replayed = service.replay(DONE_ID)
    verdict = service.latest_verdict("DEMO.NS")

    assert loaded is not None and loaded.replay
    assert replayed is not None and replayed.replay
    assert verdict is not None and verdict.replay
