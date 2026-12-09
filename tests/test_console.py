from fastapi.testclient import TestClient
from test_api import (
    CHILD_ID,
    CLAIM_ID,
    DONE_ID,
    QUARANTINE_ID,
    RUN_ID,
    FakeService,
)

from pramaan.api.app import create_app


def client() -> TestClient:
    return TestClient(create_app(FakeService()))


def test_console_page_has_the_form():
    response = client().get("/console")

    assert response.status_code == 200
    assert "Judge console" in response.text
    assert 'hx-post="/console/run"' in response.text


def test_console_run_starts_a_polling_run():
    response = client().post(
        "/console/run",
        data={
            "symbol": "DEMO.NS",
            "item": "Revenue grew.",
            "tier": "user_supplied",
        },
    )

    assert response.status_code == 200
    assert RUN_ID in response.text
    assert 'hx-trigger="every 1s"' in response.text


def test_console_done_run_renders_the_verdict():
    response = client().get(f"/console/run/{DONE_ID}")

    assert response.status_code == 200
    assert "Outlook" in response.text
    assert "62%" in response.text
    assert "policy passed" in response.text


def test_console_quarantine_and_injection_log():
    response = client().get(f"/console/run/{QUARANTINE_ID}")

    assert response.status_code == 200
    assert "Quarantined 1 document" in response.text
    assert "Injection log" in response.text
    assert "ignore previous instructions" in response.text


def test_console_feed_returns_a_child_run():
    response = client().post(
        f"/console/feed/{RUN_ID}",
        data={"item": "Revenue grew.", "tier": "user_supplied"},
    )

    assert response.status_code == 200
    assert CHILD_ID in response.text


def test_console_diff_lists_added_claims():
    response = client().get(f"/console/diff/{CHILD_ID}")

    assert response.status_code == 200
    assert "Added claims" in response.text
    assert CLAIM_ID in response.text


def test_home_renders_the_verdict_and_citation_chips():
    response = client().get("/")

    assert response.status_code == 200
    assert "Outlook" in response.text
    assert CLAIM_ID in response.text
    assert 'hx-get="/evidence/' in response.text


def test_home_without_a_verdict_links_to_the_console():
    response = client().get("/?symbol=OTHER.NS")

    assert response.status_code == 200
    assert "No verdict yet" in response.text


def test_evidence_drawer_highlights_the_quote():
    response = client().get(f"/evidence/{CLAIM_ID}")

    assert response.status_code == 200
    assert "<mark>Revenue</mark>" in response.text
    assert "sha256" in response.text
    assert "Demo filing" in response.text


def test_risk_page_lists_limits_and_stress():
    response = client().get("/risk")

    assert response.status_code == 200
    assert "max position" in response.text
    assert "index:-10%" in response.text
    assert "max drawdown" in response.text


def test_cost_panel_matches_the_trace():
    response = client().get("/cost")

    assert response.status_code == 200
    assert "By stage" in response.text
    assert "p50" in response.text
    assert "0.00100000" in response.text
    assert "15" in response.text
    assert "ingest" in response.text
    assert "src/pramaan/llm/prices.json" in response.text
