
import pytest
from pydantic import ValidationError

from app.models import (
    Incident,
    IncidentType,
    TriageResult,
    Urgency,
)


def test_incident_has_default_values():
    incident = Incident(
        id="INC-001",
        text="Checkout is slow.",
    )

    assert incident.source == "manual"
    assert incident.reporter == "unknown"
    assert incident.service == "unknown"
    assert incident.affected_services == []


def test_incident_rejects_empty_id():
    with pytest.raises(ValidationError):
        Incident(id=" ", text="Checkout is slow.")


def test_incident_rejects_empty_description():
    with pytest.raises(ValidationError):
        Incident(id="INC-002", text="   ")


def test_incident_strips_string_fields():
    incident = Incident(
        id=" INC-003 ",
        text=" Checkout is slow. ",
        service=" checkout ",
    )

    assert incident.id == "INC-003"
    assert incident.text == "Checkout is slow."
    assert incident.service == "checkout"


def test_affected_services_are_cleaned_and_deduplicated():
    incident = Incident(
        id="INC-004",
        text="Multiple services are affected.",
        affected_services=[
            " checkout ",
            "database",
            "checkout",
            "",
            "unknown",
        ],
    )

    assert incident.affected_services == ["checkout", "database"]


def test_triage_result_rejects_invalid_confidence():
    with pytest.raises(ValidationError):
        TriageResult(
            incident_id="INC-005",
            type=IncidentType.UNCLEAR,
            urgency=Urgency.P3,
            confidence=1.5,
        )
