
from pathlib import Path

from app.models import (
    Incident,
    IncidentType,
    PlanStep,
    RiskLevel,
    TriageResult,
    TraceEvent,
    Urgency,
)
from app.rules import assess_risk, enforce_urgency
from app.llm import classify_incident
from app.retrieve import retrieve_evidence
from app.correlate import correlate_incident


DEFAULT_DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DEFAULT_TRACE_PATH = (
    Path(__file__).resolve().parent.parent
    / "traces"
    / "triage.jsonl"
)


def _write_trace(
    trace_path: Path | str | None,
    step: str,
    input_summary: str,
    output: dict,
) -> None:
    if trace_path is None:
        return

    path = Path(trace_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    event = TraceEvent(
        step=step,
        input_summary=input_summary,
        output=output,
    )

    with path.open("a", encoding="utf-8") as file:
        file.write(event.model_dump_json() + "\n")


def _apply_deterministic_type(
    incident_type: IncidentType,
    risk_flags: list[str],
) -> IncidentType:
    # Protected incident categories take precedence over outage correlation.
    if "security_privacy" in risk_flags:
        return IncidentType.SECURITY_PRIVACY

    if "data_loss" in risk_flags:
        return IncidentType.DATA_LOSS

    if "widespread_outage" in risk_flags:
        return IncidentType.OUTAGE

    return incident_type


def _build_plan(
    incident: Incident,
    urgency: Urgency,
    risk_flags: list[str],
    evidence_ids: list[str],
    correlation: dict,
) -> list[PlanStep]:
    plan = [
        PlanStep(
            action="create_ticket",
            reason="Record the incident and its triage findings.",
            risk=RiskLevel.LOW,
            evidence_ids=evidence_ids,
        )
    ]

    if urgency in {Urgency.P1, Urgency.P2}:
        reason = "Notify the responsible service owner for investigation."

        if correlation.get("related_deployments"):
            reason += (
                " A recent deployment was detected; investigate it "
                "as a possible contributing factor, not a proven cause."
            )

        plan.append(
            PlanStep(
                action="page_owner",
                reason=reason,
                risk=RiskLevel.HIGH,
                evidence_ids=evidence_ids,
            )
        )

    protected_risks = {
        "security_privacy",
        "data_loss",
        "widespread_outage",
    }

    if protected_risks.intersection(risk_flags):
        plan.append(
            PlanStep(
                action="escalate",
                reason=(
                    "Escalate this protected high-risk incident "
                    "for immediate human review."
                ),
                risk=RiskLevel.HIGH,
                evidence_ids=evidence_ids,
            )
        )

    return plan


def run_triage(
    incident: Incident,
    data_dir: Path | str = DEFAULT_DATA_DIR,
    trace_path: Path | str | None = DEFAULT_TRACE_PATH,
) -> TriageResult:
    assessment = assess_risk(incident)

    _write_trace(
        trace_path,
        "risk_assessment",
        f"Assessing incident {incident.id}",
        assessment.model_dump(mode="json"),
    )

    classification = classify_incident(incident)

    incident_type = _apply_deterministic_type(
        classification.incident_type,
        assessment.risk_flags,
    )

    urgency = enforce_urgency(
        classification.urgency,
        assessment,
    )

    confidence = classification.confidence
    rationale = classification.rationale
    uncertainty = classification.uncertainty

    evidence = retrieve_evidence(
        incident,
        data_dir=data_dir,
        top_k=3,
    )

    evidence_ids = [item.doc_id for item in evidence]

    correlation = correlate_incident(
        incident,
        data_dir=data_dir,
        now=incident.timestamp,
    )

    risk_flags = list(assessment.risk_flags)

    if correlation.get("widespread_degradation"):
        if "widespread_outage" not in risk_flags:
            risk_flags.append("widespread_outage")

        # Keep the assessment consistent with the correlation result.
        if "widespread_outage" not in assessment.risk_flags:
            assessment.risk_flags.append("widespread_outage")

        # Widespread degradation is a deterministic signal that raises
        # urgency and activates protected-action restrictions.
        urgency = Urgency.P1
        assessment.block_close = True
        assessment.block_downgrade = True

        incident_type = _apply_deterministic_type(
            incident_type,
            risk_flags,
        )

        # The original classifier may have returned "unclear".
        # Confidence must reflect the additional correlation signal.
        confidence = max(confidence, 0.90)

        # Do not replace a more specific protected classification.
        if incident_type == IncidentType.OUTAGE:
            rationale = (
                "Service-health records indicate widespread degradation "
                "across multiple services. The incident is classified as "
                "an outage based on this broad-impact signal; the root "
                "cause has not been established."
            )

        uncertainty += (
            " Service-health records indicate widespread degradation. "
            "This confirms a broad-impact signal, but does not establish "
            "the underlying cause."
        )

    if not evidence:
        uncertainty += (
            " No sufficiently relevant runbook or historical "
            "incident evidence was retrieved."
        )

    if correlation.get("related_deployments"):
        uncertainty += (
            " A recent deployment is correlated with this incident, "
            "but correlation does not establish causation."
        )

    _write_trace(
        trace_path,
        "classification",
        f"Classifying incident {incident.id}",
        {
            "type": incident_type.value,
            "urgency": urgency.value,
            "confidence": confidence,
            "rationale": rationale,
        },
    )

    _write_trace(
        trace_path,
        "evidence_retrieval",
        f"Retrieving evidence for incident {incident.id}",
        {
            "evidence_ids": evidence_ids,
            "evidence_count": len(evidence),
        },
    )

    _write_trace(
        trace_path,
        "correlation",
        f"Correlating incident {incident.id}",
        correlation,
    )

    plan = _build_plan(
        incident=incident,
        urgency=urgency,
        risk_flags=risk_flags,
        evidence_ids=evidence_ids,
        correlation=correlation,
    )

    requires_approval = any(
        step.risk == RiskLevel.HIGH
        for step in plan
    )

    result = TriageResult(
        incident_id=incident.id,
        type=incident_type,
        urgency=urgency,
        confidence=confidence,
        risk_flags=risk_flags,
        evidence=evidence,
        missing_info=classification.missing_info,
        uncertainty=uncertainty,
        plan=plan,
        requires_approval=requires_approval,
    )

    _write_trace(
        trace_path,
        "triage_complete",
        f"Completed triage for incident {incident.id}",
        result.model_dump(mode="json"),
    )

    return result
