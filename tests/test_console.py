import re

from fastapi.testclient import TestClient
from test_api import (
    CHILD_ID,
    CLAIM_ID,
    DONE_ID,
    NOW,
    QUARANTINE_ID,
    RUN_ID,
    FakeService,
    a_rich_verdict,
    a_verdict,
)

from pramaan.api.app import create_app
from pramaan.api.ui import _stage_rows
from pramaan.domain.models import TraceEvent


def client(service: FakeService | None = None) -> TestClient:
    return TestClient(create_app(service or FakeService()))


class NoRateService(FakeService):
    def latest_verdict(self, symbol: str):
        return a_verdict().model_copy(update={"base_rate": None, "base_rate_n": 0})


class ProbabilityService(FakeService):
    def latest_verdict(self, symbol: str):
        return a_verdict().model_copy(update={"probability": 0.999})


class EmptyService(FakeService):
    def runs(self):
        return ()


class RichService(FakeService):
    def latest_verdict(self, symbol: str):
        return a_rich_verdict() if symbol == "DEMO.NS" else None


def test_console_page_has_the_form_and_defaults():
    response = client().get("/console")

    assert response.status_code == 200
    assert 'action="/console/run"' in response.text
    assert 'method="post"' in response.text
    assert "Skip to content" in response.text
    assert 'aria-label="Primary"' in response.text
    assert 'aria-current="page"' in response.text
    assert re.search(r'value="user_supplied"\s+selected', response.text)
    assert "Base rate" in response.text
    assert "No base rate supplied" not in response.text
    assert "Data source" in response.text
    assert "Filing URL" in response.text
    assert "Snapshot (demo)" in response.text


def test_console_run_starts_a_polling_run():
    response = client().post(
        "/console/run",
        data={
            "symbol": "DEMO.NS",
            "item": "Revenue grew.",
            "tier": "user_supplied",
            "base_rate": "0.48",
            "base_rate_n": "10",
            "horizon_days": "28",
        },
    )

    assert response.status_code == 200
    assert RUN_ID in response.text
    assert 'hx-trigger="every 1s [!document.hidden]"' in response.text


def test_console_done_run_renders_the_verdict():
    response = client().get(f"/console/run/{DONE_ID}")

    assert response.status_code == 200
    assert "<!doctype html>" in response.text
    assert "Outlook" in response.text
    assert "62.0%" in response.text
    assert "Policy passed" in response.text
    assert "50% from" in response.text
    assert "10 resolved questions" in response.text
    assert "Admission log" in response.text
    assert "exchange_filing admitted" in response.text
    assert DONE_ID in response.text


def test_console_quarantine_and_injection_log():
    response = client().get(f"/console/run/{QUARANTINE_ID}")

    assert response.status_code == 200
    assert "Quarantined 1 document(s)" in response.text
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


def test_console_invalid_symbol_has_a_human_error():
    response = client().post(
        "/console/run",
        data={"symbol": "NOT_A_SYMBOL", "tier": "user_supplied"},
    )

    assert response.status_code == 422
    assert "Symbol must look like DEMO.NS." in response.text
    assert 'aria-invalid="true"' in response.text
    assert 'value="NOT_A_SYMBOL"' in response.text
    assert "string_pattern_mismatch" not in response.text


def test_console_accepts_live_url_mode():
    service = FakeService()
    response = client(service).post(
        "/console/run",
        data={
            "symbol": "RELIANCE.NS",
            "provider_mode": "live",
            "url": "https://example.com/filing",
            "tier": "company_release",
        },
    )

    assert response.status_code == 200
    assert service.last_request is not None
    assert service.last_request.provider_mode == "live"
    assert str(service.last_request.url) == "https://example.com/filing"
    assert "Live providers" in response.text
    assert "Source URL" in response.text


def test_console_rejects_a_bad_url_with_a_human_error():
    response = client().post(
        "/console/run",
        data={"symbol": "DEMO.NS", "url": "not-a-url", "tier": "user_supplied"},
    )

    assert response.status_code == 422
    assert "Enter a full http or https URL." in response.text
    assert 'aria-invalid="true"' in response.text


def test_console_base_rate_requires_n_and_rate_together():
    response = client().post(
        "/console/run",
        data={"symbol": "DEMO.NS", "base_rate_n": "10", "tier": "user_supplied"},
    )

    assert response.status_code == 422
    assert "Enter a base rate or set n to 0." in response.text


def test_console_status_partial_announces_via_out_of_band_status():
    response = client().get(
        f"/console/run/{RUN_ID}",
        headers={"HX-Request": "true"},
    )

    assert response.status_code == 200
    assert 'role="status"' in response.text
    assert 'aria-live="polite"' in response.text
    assert 'hx-swap-oob="innerHTML"' in response.text
    assert "Run queued." in response.text


def test_console_status_direct_is_a_full_page():
    response = client().get(f"/console/run/{RUN_ID}")

    assert response.status_code == 200
    assert "<!doctype html>" in response.text
    assert "DEMO.NS run" in response.text


def test_home_renders_the_verdict_and_citation_actions():
    response = client().get("/")

    assert response.status_code == 200
    assert "Outlook" in response.text
    assert f'href="/evidence/{CLAIM_ID}"' in response.text
    assert 'aria-label="Show evidence for' in response.text
    assert ">clm_" not in response.text
    assert 'aria-current="page"' in response.text
    assert DONE_ID in response.text


def test_home_without_a_verdict_links_to_the_console():
    response = client().get("/?symbol=OTHER.NS")

    assert response.status_code == 200
    assert "No verdict yet" in response.text
    assert "Start a run in the console" in response.text


def test_home_without_a_base_rate_says_so():
    response = client(NoRateService()).get("/")

    assert response.status_code == 200
    assert "No base rate supplied" in response.text


def test_home_keeps_one_decimal_for_near_certainty():
    response = client(ProbabilityService()).get("/")

    assert response.status_code == 200
    assert "99.9%" in response.text
    assert "100.0%" not in response.text


def test_evidence_page_is_full_and_preserves_the_passage():
    response = client().get(f"/evidence/{CLAIM_ID}")

    assert response.status_code == 200
    assert "<!doctype html>" in response.text
    assert "<title>Evidence" in response.text
    assert "<mark>Revenue</mark>" in response.text
    assert "sha256" in response.text
    assert "Demo filing" in response.text
    assert "Page unknown" in response.text
    assert "characters 0 to 5" in response.text


def test_missing_evidence_is_a_human_404():
    response = client().get("/evidence/clm_ffffffffffffffff")

    assert response.status_code == 404
    assert "Evidence not found." in response.text


def test_direct_run_page_is_a_full_page():
    response = client().get(f"/console/runs/{DONE_ID}")

    assert response.status_code == 200
    assert "<!doctype html>" in response.text
    assert "DEMO.NS run" in response.text
    assert "Outlook" in response.text


def test_missing_run_is_a_human_404():
    response = client().get("/console/runs/run_ffffffffffffffff")

    assert response.status_code == 404
    assert "Run not found." in response.text


def test_risk_page_shows_exposure_and_breaches():
    response = client().get("/risk")

    assert response.status_code == 200
    assert "Demo portfolio" in response.text
    assert "Position DEMO.NS" in response.text
    assert "Sector tech" in response.text
    assert "30.0%" in response.text
    assert "8%" in response.text
    assert "25%" in response.text
    assert "Breach" in response.text
    assert "Index falls 10%" in response.text
    assert "₹6,000" in response.text


def test_cost_panel_matches_the_trace():
    response = client().get("/cost")

    assert response.status_code == 200
    assert "By stage" in response.text
    assert "p50" in response.text
    assert "0.001000" in response.text
    assert "15" in response.text
    assert "ingest" in response.text
    assert "src/pramaan/llm/prices.json" in response.text
    assert "Estimated list rate" in response.text
    assert "n=1" in response.text
    assert "DEMO.NS" in response.text


def test_cost_empty_state_has_an_action():
    response = client(EmptyService()).get("/cost")

    assert response.status_code == 200
    assert "No completed runs yet" in response.text
    assert "Start a run in the console" in response.text


def test_tables_have_captions_scopes_and_scroll_regions():
    for path in ("/cost", "/risk"):
        response = client().get(path)
        assert "<caption>" in response.text
        assert 'scope="col"' in response.text
        assert 'role="region"' in response.text
        assert 'tabindex="0"' in response.text


def test_skip_link_and_evidence_dialog_are_present():
    response = client().get("/console")

    assert 'class="skip-link" href="#main"' in response.text
    assert 'id="evidence-dialog"' in response.text
    assert 'aria-labelledby="evidence-title"' in response.text
    assert "data-close-dialog" in response.text


def test_home_renders_the_evidence_flow_and_verdict_panel():
    response = client().get("/")

    assert response.status_code == 200
    for text in (
        "Evidence Flow",
        "Source",
        "Gatekeeper",
        "Debate",
        "Impact",
        "Chance to beat NIFTY 50",
        "In plain words",
        "Outlook",
        "How pramaan works",
    ):
        assert text in response.text
    assert 'role="meter"' in response.text
    assert "data-read-aloud" in response.text
    assert 'class="flow-node' in response.text
    assert ">clm_" not in response.text


def test_home_renders_the_thesis_and_analyst_panel_when_present():
    response = client(RichService()).get("/")

    assert response.status_code == 200
    assert "Judge's thesis" in response.text
    assert "Drivers" in response.text
    assert "Dissent" in response.text
    assert "What would change this view" in response.text
    assert "Bull" in response.text
    assert "Bear" in response.text
    assert "Raises forecast" in response.text
    assert "Lowers forecast" in response.text


def test_console_run_shows_the_pipeline_progress():
    response = client().get(f"/console/run/{DONE_ID}")

    assert response.status_code == 200
    for label in (
        "Intake",
        "Gatekeeper",
        "Firewall",
        "Extracting claims",
        "Verifying",
        "Debating",
        "Judging",
        "Forecasting",
    ):
        assert label in response.text
    assert "Policy passed" in response.text


def test_cost_and_risk_have_summary_tiles_and_exposure_bars():
    cost = client().get("/cost")
    risk = client().get("/risk")

    assert "Completed runs" in cost.text
    assert "Total tokens" in cost.text
    assert "Estimated cost" in cost.text
    assert "Breaches" in risk.text
    assert 'class="exposure-bar' in risk.text


def test_shell_loads_no_external_assets():
    for path in ("/", "/console", "/cost", "/risk"):
        text = client().get(path).text
        assert "fonts.googleapis" not in text
        assert "fonts.gstatic" not in text
        assert "unpkg.com" not in text
        assert "cdn.jsdelivr.net" not in text


def test_home_uses_one_stacked_column():
    response = client().get("/")

    assert 'class="stack"' in response.text
    assert 'class="layout"' not in response.text
    assert 'class="verdict-panel' not in response.text


def test_how_it_works_link_can_open_the_details():
    response = client().get("/")

    assert "data-open-details" in response.text
    assert 'id="how-it-works"' in response.text


def test_run_result_has_a_focus_target():
    response = client().get(f"/console/run/{DONE_ID}")

    assert "data-focus-verdict" in response.text


def test_flow_nodes_do_not_render_an_empty_grid_cell():
    response = client().get("/")

    assert 'class="flow-node' in response.text
    assert 'class="node-bar"' not in response.text


def test_stage_rows_marks_the_next_stage_running():
    trace = (TraceEvent(seq=0, stage="ingest", at=NOW, duration_ms=1, cost_usd=0.0),)

    rows = _stage_rows(trace, "running")
    states = {row.label: row.state for row in rows}

    assert states["Intake"] == "done"
    assert states["Gatekeeper"] == "running"
    assert states["Verifying"] == "pending"


def test_console_offers_real_stocks_and_live_mode():
    response = client().get("/console")

    assert 'value="RELIANCE.NS"' in response.text
    assert "SBI" in response.text
    assert "provider_mode=live" in response.text
    assert "provider_mode=snapshot" in response.text


def test_console_prefills_a_real_symbol_and_live_mode():
    response = client().get("/console?symbol=SBIN.NS&provider_mode=live")

    assert 'value="SBIN.NS"' in response.text
    assert re.search(r'value="live"\s+selected', response.text)
