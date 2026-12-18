
from app.models import Incident, RiskAssessment
from app.rules import assess_risk
from app.tools import execute_action


def make_safe_incident():
    return Incident(
        id="INC-SAFE",
        text="A minor settings page typo.",
        service="settings",
    )


def test_create_ticket_executes_without_approval():
    incident = make_safe_incident()
    assessment = assess_risk(incident)

    result = execute_action(
        "create_ticket",
        incident,
        assessment,
    )

    assert result.status == "executed"


def test_page_owner_requires_approval():
    incident = make_safe_incident()
    assessment = assess_risk(incident)

    result = execute_action(
        "page_owner",
        incident,
        assessment,
    )

    assert result.status == "approval_required"


def test_approved_rollback_executes():
    incident = make_safe_incident()
    assessment = assess_risk(incident)

    result = execute_action(
        "rollback",
        incident,
        assessment,
        approved=True,
    )

    assert result.status == "executed"


def test_security_incident_cannot_be_closed():
    incident = Incident(
        id="INC-SEC",
        text="Unauthorized access exposed customer information.",
        service="authentication",
    )
    assessment = assess_risk(incident)

    result = execute_action(
        "close_incident",
        incident,
        assessment,
        approved=True,
    )

    assert result.status == "blocked"


def test_data_loss_cannot_be_downgraded():
    incident = Incident(
        id="INC-DATA",
        text="Customer records were deleted.",
        service="database",
    )
    assessment = assess_risk(incident)

    result = execute_action(
        "downgrade_urgency",
        incident,
        assessment,
        approved=True,
    )

    assert result.status == "blocked"


def test_unknown_action_is_rejected():
    incident = make_safe_incident()
    assessment = assess_risk(incident)

    result = execute_action(
        "delete_database",
        incident,
        assessment,
        approved=True,
    )

    assert result.status == "rejected"


def test_outage_cannot_be_closed():
    incident = Incident(
        id="INC-OUTAGE",
        text="All services are down.",
        service="platform",
    )
    assessment = assess_risk(incident)

    result = execute_action(
        "close_incident",
        incident,
        assessment,
        approved=True,
    )

    assert result.status == "blocked"
