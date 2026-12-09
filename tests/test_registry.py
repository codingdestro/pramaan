from pramaan.llm.registry import MODELS, spec_for


def test_all_roles_present():
    expected = {
        "firewall",
        "extractor",
        "verifier",
        "retrieval_planner",
        "bull",
        "bear",
        "risk",
        "judge",
        "forecaster",
        "explainer",
    }
    assert set(MODELS) == expected


def test_endpoints_are_known():
    assert {spec.endpoint for spec in MODELS.values()} <= {
        "chat/completions",
        "messages",
        "responses",
    }


def test_spec_for_returns_the_configured_model():
    assert spec_for("judge").model == "deepseek/deepseek-v4-pro"
    assert spec_for("forecaster").endpoint == "messages"


def test_verifier_uses_the_cheap_model():
    assert spec_for("verifier").model == "deepseek/deepseek-v4-flash"


def test_analysts_use_three_model_families():
    families = {spec_for(role).model.split("/")[0] for role in ("bull", "bear", "risk")}
    assert len(families) == 3


def test_context_windows_are_positive():
    assert all(spec.max_context > 0 for spec in MODELS.values())
