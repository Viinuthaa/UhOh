
from app.llm import classify_incident
from app.models import Incident, IncidentType, Urgency


def test_mock_classifier_detects_security_incident(monkeypatch):
    monkeypatch.setenv("LLM_MODE", "mock")

    incident = Incident(
        id="INC-SEC",
        text="Unauthorized access exposed customer information.",
        service="authentication",
    )

    result = classify_incident(incident)

    assert result.incident_type == IncidentType.SECURITY_PRIVACY
    assert result.urgency == Urgency.P1
    assert result.confidence >= 0.0


def test_mock_classifier_detects_regression(monkeypatch):
    monkeypatch.setenv("LLM_MODE", "mock")

    incident = Incident(
        id="INC-REG",
        text="Checkout errors started after deployment.",
        service="checkout",
    )

    result = classify_incident(incident)

    assert result.incident_type == IncidentType.REGRESSION


def test_mock_classifier_handles_unclear_incident(monkeypatch):
    monkeypatch.setenv("LLM_MODE", "mock")

    incident = Incident(
        id="INC-UNKNOWN",
        text="Something strange happened.",
    )

    result = classify_incident(incident)

    assert result.incident_type == IncidentType.UNCLEAR
    assert result.confidence < 0.5


def test_invalid_llm_mode_is_rejected(monkeypatch):
    monkeypatch.setenv("LLM_MODE", "invalid")

    incident = Incident(
        id="INC-TEST",
        text="Test incident",
    )

    try:
        classify_incident(incident)
        assert False, "Expected ValueError"
    except ValueError as exc:
        assert "LLM_MODE" in str(exc)
