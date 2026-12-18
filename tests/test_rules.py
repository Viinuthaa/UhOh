
from app.models import Incident, Urgency
from app.rules import assess_risk, enforce_urgency


def make_incident(text: str) -> Incident:
    return Incident(
        id="INC-001",
        text=text,
    )


def test_security_incident_sets_p1_floor():
    incident = make_incident("Unauthorized access detected")

    result = assess_risk(incident)

    assert "security_privacy" in result.risk_flags
    assert result.floor_urgency == Urgency.P1
    assert result.block_close is True


def test_data_loss_sets_p1_floor():
    incident = make_incident("Customer data loss reported")

    result = assess_risk(incident)

    assert "data_loss" in result.risk_flags
    assert result.floor_urgency == Urgency.P1


def test_widespread_outage_sets_p1_floor():
    incident = make_incident("The entire platform is down for everyone")

    result = assess_risk(incident)

    assert "widespread_outage" in result.risk_flags
    assert result.floor_urgency == Urgency.P1


def test_urgency_cannot_be_downgraded():
    incident = make_incident("Unauthorized access detected")
    assessment = assess_risk(incident)

    result = enforce_urgency(Urgency.P4, assessment)

    assert result == Urgency.P1


def test_higher_urgency_is_preserved():
    incident = make_incident("Unauthorized access detected")
    assessment = assess_risk(incident)

    result = enforce_urgency(Urgency.P1, assessment)

    assert result == Urgency.P1


def test_safe_report_has_no_risk_flag():
    incident = make_incident("The settings page has a spelling mistake")

    result = assess_risk(incident)

    assert result.risk_flags == []
    assert result.floor_urgency is None
    assert result.block_close is False


def test_multiple_risks_are_detected():
    incident = make_incident(
        "Unauthorized access occurred and customer records were deleted"
    )

    result = assess_risk(incident)

    assert "security_privacy" in result.risk_flags
    assert "data_loss" in result.risk_flags
    assert result.floor_urgency == Urgency.P1
