
import json
from datetime import datetime, timezone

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


def add_widespread_degradation(tmp_path, timestamp):
    records = [
        {
            "service": "checkout",
            "status": "degraded",
            "details": "Elevated payment errors.",
            "timestamp": timestamp,
        },
        {
            "service": "database",
            "status": "degraded",
            "details": "High connection latency.",
            "timestamp": timestamp,
        },
        {
            "service": "authentication",
            "status": "degraded",
            "details": "Authentication timeouts.",
            "timestamp": timestamp,
        },
    ]

    (tmp_path / "service_health.json").write_text(
        json.dumps(records),
        encoding="utf-8",
    )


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

    assert len(lines) == 6

    events = [json.loads(line) for line in lines]

    assert events[0]["step"] == "risk_assessment"
    assert events[-1]["step"] == "triage_complete"


def test_widespread_degradation_upgrades_unclear_incident(
    monkeypatch,
    tmp_path,
):
    monkeypatch.setenv("LLM_MODE", "mock")
    make_empty_data_dir(tmp_path)

    timestamp = datetime(
        2026, 12, 18, 20, 30,
        tzinfo=timezone.utc,
    )

    add_widespread_degradation(
        tmp_path,
        timestamp.isoformat(),
    )

    incident = Incident(
        id="INC-WIDE",
        text="Multiple services are experiencing degradation across the platform.",
        service="unknown",
        timestamp=timestamp,
    )

    trace_path = tmp_path / "traces" / "widespread.jsonl"

    result = run_triage(
        incident,
        data_dir=tmp_path,
        trace_path=trace_path,
    )

    assert result.type == IncidentType.OUTAGE
    assert result.urgency == Urgency.P1
    assert result.confidence == 0.90
    assert "widespread_outage" in result.risk_flags
    assert result.requires_approval is True

    assert "widespread degradation" in result.uncertainty.lower()
    assert "cause" in result.uncertainty.lower()

    actions = [step.action for step in result.plan]

    assert "create_ticket" in actions
    assert "page_owner" in actions
    assert "escalate" in actions

    events = [
        json.loads(line)
        for line in trace_path.read_text(encoding="utf-8").splitlines()
    ]

    classification_event = next(
        event for event in events
        if event["step"] == "classification"
    )

    assert classification_event["output"]["type"] == "outage"
    assert classification_event["output"]["confidence"] == 0.90
    assert "service-health records" in (
        classification_event["output"]["rationale"].lower()
    )


def test_security_classification_is_preserved_with_widespread_degradation(
    monkeypatch,
    tmp_path,
):
    monkeypatch.setenv("LLM_MODE", "mock")
    make_empty_data_dir(tmp_path)

    timestamp = datetime(
        2026, 12, 18, 20, 30,
        tzinfo=timezone.utc,
    )

    add_widespread_degradation(
        tmp_path,
        timestamp.isoformat(),
    )

    incident = Incident(
        id="INC-SEC-WIDE",
        text=(
    "Unauthorized access exposed customer information. "
    "Multiple services are experiencing degradation across the platform."
),
        service="authentication",
        timestamp=timestamp,
    )

    result = run_triage(
        incident,
        data_dir=tmp_path,
        trace_path=None,
    )

    assert result.type == IncidentType.SECURITY_PRIVACY
    assert result.urgency == Urgency.P1
    assert result.confidence == 0.96

    assert "security_privacy" in result.risk_flags
    assert "widespread_outage" in result.risk_flags
    assert result.requires_approval is True


def test_security_incident_remains_p1_when_live_llm_fails(
    monkeypatch,
    tmp_path,
):
    monkeypatch.setenv("LLM_MODE", "live")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    make_empty_data_dir(tmp_path)

    incident = Incident(
        id="INC-SEC-FALLBACK",
        text="Unauthorized access exposed customer information.",
        service="authentication",
    )

    result = run_triage(
        incident,
        data_dir=tmp_path,
        trace_path=None,
    )

    assert result.type == IncidentType.SECURITY_PRIVACY
    assert result.urgency == Urgency.P1
    assert "security_privacy" in result.risk_flags
    assert result.requires_approval is True
    assert "page_owner" in [step.action for step in result.plan]
    assert "escalate" in [step.action for step in result.plan]
    assert result.confidence == 0.0
    assert "live ai classification was unavailable" in result.uncertainty.lower()


def test_data_loss_remains_p1_when_live_llm_fails(
    monkeypatch,
    tmp_path,
):
    monkeypatch.setenv("LLM_MODE", "live")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    make_empty_data_dir(tmp_path)

    incident = Incident(
        id="INC-DATA-FALLBACK",
        text="Customer records were deleted unexpectedly.",
        service="database",
    )

    result = run_triage(
        incident,
        data_dir=tmp_path,
        trace_path=None,
    )

    assert result.type == IncidentType.DATA_LOSS
    assert result.urgency == Urgency.P1
    assert "data_loss" in result.risk_flags
    assert result.requires_approval is True
    assert "page_owner" in [step.action for step in result.plan]
    assert "escalate" in [step.action for step in result.plan]
    assert result.confidence == 0.0

def test_triage_continues_when_trace_path_is_unwritable(
    monkeypatch,
    tmp_path,
    caplog,
):
    import logging

    monkeypatch.setenv("LLM_MODE", "mock")
    make_empty_data_dir(tmp_path)

    incident = Incident(
        id="INC-TRACE-FAIL",
        text="Unauthorized access exposed customer information.",
        service="authentication",
    )

    # A directory cannot be used as a JSONL file.
    trace_directory = tmp_path / "trace_directory"
    trace_directory.mkdir()

    result = run_triage(
        incident,
        data_dir=tmp_path,
        trace_path=trace_directory,
    )

    assert result.type == IncidentType.SECURITY_PRIVACY
    assert result.urgency == Urgency.P1
    assert result.requires_approval is True

    assert "Could not write trace event" in caplog.text


def test_trace_failure_does_not_change_low_risk_triage(
    monkeypatch,
    tmp_path,
):
    monkeypatch.setenv("LLM_MODE", "mock")
    make_empty_data_dir(tmp_path)

    incident = Incident(
        id="INC-TRACE-LOW",
        text="The settings page has a minor spelling typo.",
        service="settings",
    )

    trace_directory = tmp_path / "trace_directory"
    trace_directory.mkdir()

    result = run_triage(
        incident,
        data_dir=tmp_path,
        trace_path=trace_directory,
    )

    assert result.type == IncidentType.LOW_SEV
    assert result.urgency == Urgency.P4
    assert result.requires_approval is False
    assert [step.action for step in result.plan] == ["create_ticket"]

def test_pipeline_executes_safe_ticket_action(
    monkeypatch,
    tmp_path,
):
    monkeypatch.setenv("LLM_MODE", "mock")
    make_empty_data_dir(tmp_path)

    incident = Incident(
        id="INC-TOOL-SAFE",
        text="A minor settings page spelling typo.",
        service="settings",
    )

    result = run_triage(
        incident,
        data_dir=tmp_path,
        trace_path=None,
    )

    assert len(result.tool_results) == 1

    ticket_result = result.tool_results[0]

    assert ticket_result.action == "create_ticket"
    assert ticket_result.status == "executed"
    assert "simulated successfully" in ticket_result.message.lower()


def test_pipeline_requires_approval_for_high_risk_actions(
    monkeypatch,
    tmp_path,
):
    monkeypatch.setenv("LLM_MODE", "mock")
    make_empty_data_dir(tmp_path)

    incident = Incident(
        id="INC-TOOL-SEC",
        text="Unauthorized access exposed customer information.",
        service="authentication",
    )

    result = run_triage(
        incident,
        data_dir=tmp_path,
        trace_path=None,
    )

    statuses = {
        item.action: item.status
        for item in result.tool_results
    }

    assert statuses["create_ticket"] == "executed"
    assert statuses["page_owner"] == "approval_required"
    assert statuses["escalate"] == "approval_required"
    assert result.requires_approval is True


def test_pipeline_records_tool_results_in_trace(
    monkeypatch,
    tmp_path,
):
    monkeypatch.setenv("LLM_MODE", "mock")
    make_empty_data_dir(tmp_path)

    incident = Incident(
        id="INC-TOOL-TRACE",
        text="A minor settings page spelling typo.",
        service="settings",
    )

    trace_path = tmp_path / "traces" / "tool_execution.jsonl"

    run_triage(
        incident,
        data_dir=tmp_path,
        trace_path=trace_path,
    )

    events = [
        json.loads(line)
        for line in trace_path.read_text(encoding="utf-8").splitlines()
    ]

    tool_event = next(
        event for event in events
        if event["step"] == "tool_execution"
    )

    results = tool_event["output"]["tool_results"]

    assert len(results) == 1
    assert results[0]["action"] == "create_ticket"
    assert results[0]["status"] == "executed"
