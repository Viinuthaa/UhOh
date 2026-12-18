import pytest
from pydantic import ValidationError

from app.models import (
    Incident,
    Urgency,
    TriageResult,
    IncidentType
)


def test_incident_creation():
    incident = Incident(
        id="INC-001",
        text="Checkout is failing"
    )

    assert incident.id == "INC-001"
    assert incident.source == "manual"


def test_invalid_urgency_rejected():
    with pytest.raises(ValidationError):
        TriageResult(
            incident_id="INC-001",
            type=IncidentType.UNCLEAR,
            urgency="P5",
            confidence=0.5
        )


def test_invalid_confidence_rejected():
    with pytest.raises(ValidationError):
        TriageResult(
            incident_id="INC-001",
            type=IncidentType.UNCLEAR,
            urgency=Urgency.P4,
            confidence=1.5
        )