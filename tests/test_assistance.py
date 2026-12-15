from io import BytesIO

import pytest

from sentinelai.business import forecast
from sentinelai.summaries import assist, summary_facts


def test_business_scenario():
    estimate = forecast([0.9, 0.4, 0.1], 0.5, 6, 60, 100)
    assert estimate["review_count"] == 1
    assert estimate["deferred_hours"] == pytest.approx(0.2)
    assert estimate["expected_missed_tp"] == pytest.approx(0.5)
    assert estimate["estimated_cost"] == pytest.approx(56)


def test_summary_local_and_fallback(monkeypatch):
    facts = summary_facts({"prediction": "FalsePositive", "risk_score": 10,
                           "p_TruePositive": .1, "uncertainty": .15,
                           "intake_evidence": 2, "intake_alerts": 1,
                           "description": "untrusted free text"})
    assert "description" not in facts
    assert assist(facts)[0] == "Template-generated summary"
    monkeypatch.setenv("SENTINELAI_OLLAMA_MODEL", "test-model")
    def respond(request, timeout):
        assert request.full_url == "http://127.0.0.1:11434/api/generate"
        assert b"untrusted" not in request.data
        return BytesIO(b'{"response":"Review intake evidence."}')
    monkeypatch.setattr("urllib.request.urlopen", respond)
    assert assist(facts, use_local=True) == (
        "Assistive AI — Human review required", "Review intake evidence."
    )
