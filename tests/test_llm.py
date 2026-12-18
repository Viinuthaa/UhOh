
from types import SimpleNamespace

from app.llm import classify_incident
from app.models import Incident, IncidentType, Urgency


def make_incident():
    return Incident(
        id="INC-TEST",
        text="Checkout is behaving unexpectedly.",
        service="checkout",
    )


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

    try:
        classify_incident(make_incident())
        assert False, "Expected ValueError"
    except ValueError as exc:
        assert "LLM_MODE" in str(exc)


def test_live_mode_handles_missing_api_key(monkeypatch):
    monkeypatch.setenv("LLM_MODE", "live")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    result = classify_incident(make_incident())

    assert result.incident_type == IncidentType.UNCLEAR
    assert result.confidence == 0.0
    assert "missing API key" in result.uncertainty


def test_live_mode_handles_api_failure(monkeypatch):
    monkeypatch.setenv("LLM_MODE", "live")
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")

    class FakeOpenAI:
        def __init__(self, **kwargs):
            pass

        @property
        def chat(self):
            raise RuntimeError("Simulated provider failure")

    monkeypatch.setattr("app.llm.OpenAI", FakeOpenAI)

    result = classify_incident(make_incident())

    assert result.incident_type == IncidentType.UNCLEAR
    assert result.confidence == 0.0
    assert "unexpected error" in result.uncertainty


def test_live_mode_handles_invalid_json(monkeypatch):
    monkeypatch.setenv("LLM_MODE", "live")
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")

    fake_response = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(content="not valid json")
            )
        ]
    )

    class FakeOpenAI:
        def __init__(self, **kwargs):
            self.chat = SimpleNamespace(
                completions=SimpleNamespace(
                    create=lambda **kwargs: fake_response
                )
            )

    monkeypatch.setattr("app.llm.OpenAI", FakeOpenAI)

    result = classify_incident(make_incident())

    assert result.incident_type == IncidentType.UNCLEAR
    assert result.confidence == 0.0
    assert "invalid model response" in result.uncertainty


def test_live_mode_handles_empty_response(monkeypatch):
    monkeypatch.setenv("LLM_MODE", "live")
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")

    fake_response = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(content=" ")
            )
        ]
    )

    class FakeOpenAI:
        def __init__(self, **kwargs):
            self.chat = SimpleNamespace(
                completions=SimpleNamespace(
                    create=lambda **kwargs: fake_response
                )
            )

    monkeypatch.setattr("app.llm.OpenAI", FakeOpenAI)

    result = classify_incident(make_incident())

    assert result.incident_type == IncidentType.UNCLEAR
    assert result.confidence == 0.0
    assert "empty model response" in result.uncertainty


def test_live_mode_accepts_valid_classification(monkeypatch):
    monkeypatch.setenv("LLM_MODE", "live")
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")

    valid_json = (
        '{"incident_type":"regression",'
        '"urgency":"P2",'
        '"confidence":0.86,'
        '"missing_info":[],'
        '"uncertainty":"Cause not confirmed.",'
        '"rationale":"The report mentions a deployment."}'
    )

    fake_response = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(content=valid_json)
            )
        ]
    )

    class FakeOpenAI:
        def __init__(self, **kwargs):
            self.chat = SimpleNamespace(
                completions=SimpleNamespace(
                    create=lambda **kwargs: fake_response
                )
            )

    monkeypatch.setattr("app.llm.OpenAI", FakeOpenAI)

    result = classify_incident(make_incident())

    assert result.incident_type == IncidentType.REGRESSION
    assert result.urgency == Urgency.P2
    assert result.confidence == 0.86
