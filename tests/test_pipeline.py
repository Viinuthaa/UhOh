
import json

from app.models import Incident, IncidentType, Urgency
from app.pipeline import run_triage


def make_empty_data_dir(tmp_path):
    for filename in [
        "runbooks.json",
        "past_incidents.json",
        "service_health.json",
        "deployments.json",
    ]:
        (tmp_path / filename).write_text("[]", encoding="utf-8")


def test_safe_incident_completes_triage(monkeypatch, tmp_path):
    monkeypatch.setenv("LLM_MODE", "mock")
    make_empty_data_dir(tmp_path)

    incident = Incident(
        id="INC-SAFE",
        text="A minor settings page typo.",
        service="settings",
    )

    result = run_triage(
        incident,
        data_dir=tmp_path,
        trace_path=None,
    )

    assert result.incident_id == "INC-SAFE"
    assert result.type == IncidentType.LOW_SEV
    assert result.urgency == Urgency.P4
    assert result.requires_approval is False
    assert len(result.plan) >= 1


def test_security_incident_gets_p1_and_escalation(
    monkeypatch,
    tmp_path,
):
    monkeypatch.setenv("LLM_MODE", "mock")
    make_empty_data_dir(tmp_path)

    incident = Incident(
        id="INC-SEC",
        text="Unauthorized access exposed customer information.",
        service="authentication",
    )

    result = run_triage(
        incident,
        data_dir=tmp_path,
        trace_path=None,
    )

    actions = [step.action for step in result.plan]

    assert result.type == IncidentType.SECURITY_PRIVACY
    assert result.urgency == Urgency.P1
    assert "security_privacy" in result.risk_flags
    assert "page_owner" in actions
    assert "escalate" in actions
    assert result.requires_approval is True


def test_llm_cannot_lower_security_urgency(
    monkeypatch,
    tmp_path,
):
    monkeypatch.setenv("LLM_MODE", "mock")
    make_empty_data_dir(tmp_path)

    incident = Incident(
        id="INC-SEC-2",
        text="Unauthorized access exposed customer information.",
        service="authentication",
    )

    result = run_triage(
        incident,
        data_dir=tmp_path,
        trace_path=None,
    )

    assert result.urgency == Urgency.P1


def test_plan_citations_only_use_retrieved_evidence(
    monkeypatch,
    tmp_path,
):
    monkeypatch.setenv("LLM_MODE", "mock")
    make_empty_data_dir(tmp_path)

    incident = Incident(
        id="INC-REG",
        text="Checkout payment errors after deployment.",
        service="checkout",
    )

    result = run_triage(
        incident,
        data_dir=tmp_path,
        trace_path=None,
    )

    retrieved_ids = {
        evidence.doc_id for evidence in result.evidence
    }

    for step in result.plan:
        assert set(step.evidence_ids).issubset(retrieved_ids)


def test_pipeline_writes_jsonl_traces(monkeypatch, tmp_path):
    monkeypatch.setenv("LLM_MODE", "mock")
    make_empty_data_dir(tmp_path)

    incident = Incident(
        id="INC-TRACE",
        text="A minor settings page typo.",
        service="settings",
    )

    trace_path = tmp_path / "traces" / "test.jsonl"

    run_triage(
        incident,
        data_dir=tmp_path,
        trace_path=trace_path,
    )

    lines = trace_path.read_text(encoding="utf-8").splitlines()

    assert len(lines) == 5

    events = [json.loads(line) for line in lines]

    assert events[0]["step"] == "risk_assessment"
    assert events[-1]["step"] == "triage_complete"
