import re
from pathlib import Path

from fastapi.testclient import TestClient
from test_api import CLAIM_ID, DONE_ID, FakeService

from pramaan.api.app import create_app


def client() -> TestClient:
    return TestClient(create_app(FakeService()))


def _luminance(value: str) -> float:
    raw = value.lstrip("#")
    channels = [int(raw[index : index + 2], 16) / 255 for index in (0, 2, 4)]
    linear = [
        channel / 12.92 if channel <= 0.03928 else ((channel + 0.055) / 1.055) ** 2.4
        for channel in channels
    ]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def _contrast(left: str, right: str) -> float:
    high, low = sorted((_luminance(left), _luminance(right)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def test_pages_have_skip_links_and_active_navigation():
    pages = [
        ("/", "Verdict"),
        ("/console", "Console"),
        ("/cost", "Cost"),
        ("/risk", "Risk"),
        (f"/console/runs/{DONE_ID}", "Console"),
        (f"/evidence/{CLAIM_ID}", "Verdict"),
    ]
    for path, label in pages:
        response = client().get(path)
        assert response.status_code == 200
        assert 'class="skip-link" href="#main"' in response.text
        assert f'aria-current="page">{label}</a>' in response.text


def test_console_has_a_live_status_and_accessible_dialog():
    response = client().get("/console")

    assert 'role="status"' in response.text
    assert 'aria-live="polite"' in response.text
    assert 'aria-atomic="true"' in response.text
    assert 'id="evidence-dialog"' in response.text
    assert 'aria-labelledby="evidence-title"' in response.text
    assert "data-close-dialog" in response.text


def test_console_tier_default_is_user_supplied():
    response = client().get("/console")

    assert re.search(r'value="user_supplied"\s+selected', response.text)


def test_feed_form_defaults_to_user_supplied():
    response = client().get(f"/console/runs/{DONE_ID}")

    assert re.search(r'value="user_supplied"\s+selected', response.text)


def test_citations_have_descriptive_names_and_full_page_fallbacks():
    response = client().get("/")

    assert f'href="/evidence/{CLAIM_ID}"' in response.text
    assert 'aria-label="Show evidence for' in response.text
    assert ">clm_" not in response.text


def test_cost_and_risk_tables_have_captions_and_scopes():
    for path in ("/cost", "/risk"):
        response = client().get(path)
        assert "<caption>" in response.text
        assert 'scope="col"' in response.text
        assert 'role="region"' in response.text
        assert 'tabindex="0"' in response.text


def test_contrast_tokens_meet_the_contract():
    assert _contrast("#6b645c", "#f7f5f1") >= 4.5
    assert _contrast("#7d766b", "#fffdf8") >= 3.0
    assert _contrast("#bdb4a6", "#141210") >= 4.5
    assert _contrast("#8e8477", "#1d1a16") >= 3.0
    assert _contrast("#7ad7b8", "#141210") >= 4.5


def test_css_keeps_minimum_target_sizes():
    css = Path("src/pramaan/api/static/app.css").read_text(encoding="utf-8")

    assert re.search(r"\.chip\s*\{[^}]*min-height:\s*2\.25rem", css)
    assert re.search(r"\.button\s*\{[^}]*min-height:\s*2\.75rem", css)


def test_console_form_has_a_no_script_fallback():
    response = client().get("/console")

    assert 'action="/console/run"' in response.text
    assert 'method="post"' in response.text
    assert "hx-post" not in response.text
